import io
import os
import sys
import uuid

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from starlette.datastructures import Headers, UploadFile
from sqlalchemy import delete, select

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

import database
import main
import models
import security
import cloudinary_utils


@pytest_asyncio.fixture
async def gallery_context(monkeypatch):
    """Use the CI PostgreSQL service and the application's real lifespan/schema."""
    async with main.app.router.lifespan_context(main.app):
        async with database.AsyncSessionLocal() as db:
            suffix = uuid.uuid4().hex
            owner = models.User(
                role=models.RoleEnum.agent,
                name="Gallery Owner",
                email=f"gallery-owner-{suffix}@example.test",
                phone="08000000001",
                is_verified=False,
                is_active=True,
                token_version=1,
                password_hash="not-used-in-this-test",
            )
            other_agent = models.User(
                role=models.RoleEnum.agent,
                name="Other Agent",
                email=f"gallery-other-{suffix}@example.test",
                phone="08000000002",
                is_verified=False,
                is_active=True,
                token_version=1,
                password_hash="not-used-in-this-test",
            )
            db.add_all([owner, other_agent])
            await db.flush()
            prop = models.Property(
                agent_id=owner.id,
                title="Gallery integration property",
                description="Test listing",
                price=100000,
                property_type=models.PropertyTypeEnum.rent,
                bedrooms=2,
                bathrooms=1,
                neighborhood="Test neighbourhood",
                address="1 Test Street, Ibadan, Nigeria",
                status=models.PropertyStatusEnum.pending,
                is_verified=False,
            )
            db.add(prop)
            await db.commit()
            await db.refresh(owner)
            await db.refresh(other_agent)
            await db.refresh(prop)

            yield {
                "owner": owner,
                "other": other_agent,
                "property": prop,
                "owner_token": security.create_access_token(owner.id, owner.role.value, owner.token_version),
                "other_token": security.create_access_token(other_agent.id, other_agent.role.value, other_agent.token_version),
            }

            await db.execute(delete(models.PropertyImage).where(models.PropertyImage.property_id == prop.id))
            await db.execute(delete(models.Property).where(models.Property.id == prop.id))
            await db.execute(delete(models.User).where(models.User.id.in_([owner.id, other_agent.id])))
            await db.commit()


@pytest.mark.asyncio
async def test_gallery_upload_set_main_delete_and_ownership(gallery_context, monkeypatch):
    context = gallery_context
    uploaded_urls = []
    deleted_urls = []

    async def fake_upload(_file):
        url = f"https://res.cloudinary.com/test-cloud/image/upload/trust_estate/{uuid.uuid4().hex}.png"
        uploaded_urls.append(url)
        return url

    def fake_delete(url):
        deleted_urls.append(url)
        return True

    monkeypatch.setattr(main.cloudinary_utils, "upload_image", fake_upload)
    monkeypatch.setattr(main.cloudinary_utils, "delete_image", fake_delete)

    async with AsyncClient(
        transport=ASGITransport(app=main.app),
        base_url="http://test",
    ) as client:
        property_id = context["property"].id
        other_headers = {"Authorization": f"Bearer {context['other_token']}"}
        owner_headers = {"Authorization": f"Bearer {context['owner_token']}"}

        denied = await client.post(
            f"/properties/{property_id}/images",
            headers=other_headers,
            files={"file": ("photo.png", b"fake", "image/png")},
        )
        assert denied.status_code == 403

        first = await client.post(
            f"/properties/{property_id}/images",
            headers=owner_headers,
            files={"file": ("first.png", b"fake", "image/png")},
        )
        assert first.status_code == 201, first.text
        first_image = first.json()
        assert first_image["is_main"] is True

        second = await client.post(
            f"/properties/{property_id}/images?is_main=true",
            headers=owner_headers,
            files={"file": ("second.png", b"fake", "image/png")},
        )
        assert second.status_code == 201, second.text
        second_image = second.json()
        assert second_image["is_main"] is True

        denied_main = await client.put(
            f"/properties/{property_id}/images/{first_image['id']}/main",
            headers=other_headers,
        )
        assert denied_main.status_code == 403
        denied_delete = await client.delete(
            f"/properties/{property_id}/images/{first_image['id']}",
            headers=other_headers,
        )
        assert denied_delete.status_code == 403

        async with database.AsyncSessionLocal() as db:
            images = (await db.execute(
                select(models.PropertyImage)
                .where(models.PropertyImage.property_id == property_id)
                .order_by(models.PropertyImage.id)
            )).scalars().all()
            assert len(images) == 2
            assert sum(image.is_main for image in images) == 1

        changed = await client.put(
            f"/properties/{property_id}/images/{first_image['id']}/main",
            headers=owner_headers,
        )
        assert changed.status_code == 200, changed.text
        assert changed.json()["is_main"] is True

        wrong_property = await client.put(
            f"/properties/{property_id}/images/999999/main",
            headers=owner_headers,
        )
        assert wrong_property.status_code == 404

        removed = await client.delete(
            f"/properties/{property_id}/images/{first_image['id']}",
            headers=owner_headers,
        )
        assert removed.status_code == 204

        async with database.AsyncSessionLocal() as db:
            remaining = (await db.execute(
                select(models.PropertyImage).where(
                    models.PropertyImage.property_id == property_id
                )
            )).scalars().all()
            assert len(remaining) == 1
            assert remaining[0].id == second_image["id"]
            assert remaining[0].is_main is True

        assert uploaded_urls[0] in deleted_urls


@pytest.mark.asyncio
async def test_image_upload_rejects_mismatched_file_signature(monkeypatch):
    monkeypatch.setenv("CLOUDINARY_CLOUD_NAME", "test-cloud")
    monkeypatch.setenv("CLOUDINARY_API_KEY", "test-key")
    monkeypatch.setenv("CLOUDINARY_API_SECRET", "test-secret")

    upload = UploadFile(
        filename="not-really-a-png.png",
        file=io.BytesIO(b"this is not a PNG"),
        headers=Headers({"content-type": "image/png"}),
    )
    with pytest.raises(cloudinary_utils.ImageUploadError) as error:
        await cloudinary_utils.upload_image(upload)
    assert error.value.status_code == 415
