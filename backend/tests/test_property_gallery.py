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
                email=f"gallery-owner-{suffix}@example.com",
                phone="08000000001",
                is_verified=False,
                is_active=True,
                token_version=1,
                password_hash="not-used-in-this-test",
            )
            other_agent = models.User(
                role=models.RoleEnum.agent,
                name="Other Agent",
                email=f"gallery-other-{suffix}@example.com",
                phone="08000000002",
                is_verified=False,
                is_active=True,
                token_version=1,
                password_hash="not-used-in-this-test",
            )
            admin = models.User(
                role=models.RoleEnum.admin, name="Gallery Admin",
                email=f"gallery-admin-{suffix}@example.com", phone="08000000010",
                is_active=True, token_version=1,
            )
            db.add_all([owner, other_agent, admin])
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
                "admin": admin,
                "property": prop,
                "owner_token": security.create_access_token(owner.id, owner.role.value, owner.token_version),
                "other_token": security.create_access_token(other_agent.id, other_agent.role.value, other_agent.token_version),
                "admin_token": security.create_access_token(admin.id, admin.role.value, admin.token_version),
            }

            owned_property_ids = select(models.Property.id).where(models.Property.agent_id == owner.id)
            await db.execute(delete(models.InspectionRequest).where(models.InspectionRequest.property_id.in_(owned_property_ids)))
            await db.execute(delete(models.PropertyImage).where(models.PropertyImage.property_id.in_(owned_property_ids)))
            await db.execute(delete(models.Property).where(models.Property.agent_id == owner.id))
            await db.execute(delete(models.AuthRateLimit).where(models.AuthRateLimit.key.like("public:inspection:%")))
            await db.execute(delete(models.AuthRateLimit).where(models.AuthRateLimit.key.like("public:register:%")))
            await db.execute(delete(models.Notification).where(
                (models.Notification.user_id.in_([owner.id, other_agent.id, admin.id]))
                | (models.Notification.recipient_role == models.RoleEnum.admin)
            ))
            await db.execute(delete(models.User).where(models.User.id.in_([owner.id, other_agent.id, admin.id])))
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


def test_vercel_refresh_cookie_supports_cross_site_api(monkeypatch):
    monkeypatch.setenv("VERCEL", "1")
    monkeypatch.setenv("VERCEL_ENV", "preview")
    cookie = security.get_cookie_config()
    assert cookie["secure"] is True
    assert cookie["samesite"] == "none"
    assert cookie["httponly"] is True
    assert cookie["path"] == "/auth"


@pytest.mark.asyncio
async def test_refresh_and_logout_reject_untrusted_origins(gallery_context, monkeypatch):
    monkeypatch.setenv("ALLOWED_ORIGINS", "http://localhost:5173")
    async with AsyncClient(
        transport=ASGITransport(app=main.app),
        base_url="http://test",
    ) as client:
        client.cookies.set("refresh_token", "invalid-token", path="/auth")
        evil_headers = {"Origin": "https://attacker.example"}
        refresh = await client.post(
            "/auth/refresh",
            headers=evil_headers,
        )
        logout = await client.post(
            "/auth/logout",
            headers=evil_headers,
        )
        assert refresh.status_code == 403
        assert logout.status_code == 403

        allowed_refresh = await client.post(
            "/auth/refresh",
            headers={"Origin": "http://localhost:5173"},
        )
        assert allowed_refresh.status_code == 401


@pytest_asyncio.fixture
async def legal_context():
    async with main.app.router.lifespan_context(main.app):
        async with database.AsyncSessionLocal() as db:
            suffix = uuid.uuid4().hex
            lawyer = models.User(role=models.RoleEnum.lawyer, name="Verified Lawyer", email=f"lawyer-{suffix}@example.com", phone="08000000003", is_verified=True, is_active=True, token_version=1, bar_enrollment_number=f"NBA-{suffix}")
            other_lawyer = models.User(role=models.RoleEnum.lawyer, name="Other Lawyer", email=f"other-lawyer-{suffix}@example.com", phone="08000000004", is_verified=True, is_active=True, token_version=1, bar_enrollment_number=f"NBA-OTHER-{suffix}")
            admin = models.User(role=models.RoleEnum.admin, name="Test Admin", email=f"admin-{suffix}@example.com", phone="08000000005", is_active=True, token_version=1)
            agent = models.User(role=models.RoleEnum.agent, name="Test Agent", email=f"agent-{suffix}@example.com", phone="08000000006", is_active=True, token_version=1)
            unverified_lawyer = models.User(role=models.RoleEnum.lawyer, name="Awaiting Verification", email=f"awaiting-{suffix}@example.com", phone="08000000008", is_active=True, token_version=1)
            db.add_all([lawyer, other_lawyer, admin, agent, unverified_lawyer])
            await db.flush()
            lead = models.LegalRequest(name="Client", phone="08000000007", service_type="Title Verification", message="Please review the title documents.")
            db.add(lead)
            await db.commit()
            await db.refresh(lead)
            yield {
                "lawyer": lawyer, "other_lawyer": other_lawyer, "admin": admin,
                "agent": agent, "unverified_lawyer": unverified_lawyer, "lead": lead,
                "lawyer_token": security.create_access_token(lawyer.id, lawyer.role.value, lawyer.token_version),
                "other_lawyer_token": security.create_access_token(other_lawyer.id, other_lawyer.role.value, other_lawyer.token_version),
                "admin_token": security.create_access_token(admin.id, admin.role.value, admin.token_version),
            }
            user_ids = [lawyer.id, other_lawyer.id, admin.id, agent.id, unverified_lawyer.id]
            await db.execute(delete(models.Notification).where(
                (models.Notification.user_id.in_(user_ids))
                | (models.Notification.recipient_role == models.RoleEnum.admin)
            ))
            await db.execute(delete(models.LegalRequest).where(models.LegalRequest.id == lead.id))
            await db.execute(delete(models.User).where(models.User.id.in_(user_ids)))
            await db.commit()


@pytest.mark.asyncio
async def test_admin_assignment_and_lawyer_owned_legal_lead_updates(legal_context):
    context = legal_context
    async with AsyncClient(transport=ASGITransport(app=main.app), base_url="http://test") as client:
        admin_headers = {"Authorization": f"Bearer {context['admin_token']}"}
        lawyer_headers = {"Authorization": f"Bearer {context['lawyer_token']}"}
        other_headers = {"Authorization": f"Bearer {context['other_lawyer_token']}"}
        lead_id = context["lead"].id

        missing_bar = await client.patch(
            f"/users/{context['unverified_lawyer'].id}", headers=admin_headers,
            json={"is_verified": True},
        )
        assert missing_bar.status_code == 422
        verified = await client.patch(
            f"/users/{context['unverified_lawyer'].id}", headers=admin_headers,
            json={"bar_enrollment_number": f"NBA-NEW-{uuid.uuid4().hex}", "is_verified": True},
        )
        assert verified.status_code == 200 and verified.json()["is_verified"] is True

        invalid = await client.patch(f"/admin/legal-requests/{lead_id}", headers=admin_headers, json={"lawyer_id": context["agent"].id})
        assert invalid.status_code == 404
        assigned = await client.patch(f"/admin/legal-requests/{lead_id}", headers=admin_headers, json={"lawyer_id": context["lawyer"].id})
        assert assigned.status_code == 200, assigned.text
        assert assigned.json()["lawyer"]["id"] == context["lawyer"].id

        async with database.AsyncSessionLocal() as db:
            notice = (await db.execute(select(models.Notification).where(
                models.Notification.user_id == context["lawyer"].id,
                models.Notification.notification_type == "legal_request_assigned",
            ))).scalar_one_or_none()
            assert notice is not None

        own = await client.get("/lawyer/legal-requests/", headers=lawyer_headers)
        other = await client.get("/lawyer/legal-requests/", headers=other_headers)
        assert own.status_code == 200 and [r["id"] for r in own.json()] == [lead_id]
        assert other.status_code == 200 and other.json() == []

        forbidden = await client.patch(f"/lawyer/legal-requests/{lead_id}", headers=other_headers, json={"status": "contacted"})
        assert forbidden.status_code == 404
        updated = await client.patch(f"/lawyer/legal-requests/{lead_id}", headers=lawyer_headers, json={"status": "contacted"})
        assert updated.status_code == 200, updated.text
        assert updated.json()["status"] == "contacted"
        cannot_requeue = await client.patch(f"/lawyer/legal-requests/{lead_id}", headers=lawyer_headers, json={"status": "pending"})
        assert cannot_requeue.status_code == 422
        completed = await client.patch(f"/lawyer/legal-requests/{lead_id}", headers=lawyer_headers, json={"status": "completed"})
        assert completed.status_code == 200 and completed.json()["status"] == "completed"
        closed_transition = await client.patch(f"/lawyer/legal-requests/{lead_id}", headers=lawyer_headers, json={"status": "contacted"})
        assert closed_transition.status_code == 409
        admin_status = await client.patch(f"/admin/legal-requests/{lead_id}", headers=admin_headers, json={"status": "cancelled"})
        assert admin_status.status_code == 200
        async with database.AsyncSessionLocal() as db:
            status_notice = (await db.execute(select(models.Notification).where(
                models.Notification.user_id == context["lawyer"].id,
                models.Notification.notification_type == "legal_request_status_admin",
            ))).scalar_one_or_none()
            assert status_notice is not None
        unassigned = await client.patch(f"/admin/legal-requests/{lead_id}", headers=admin_headers, json={"lawyer_id": None})
        assert unassigned.status_code == 200 and unassigned.json()["lawyer_id"] is None
        async with database.AsyncSessionLocal() as db:
            notice = (await db.execute(select(models.Notification).where(
                models.Notification.user_id == context["lawyer"].id,
                models.Notification.notification_type == "legal_request_unassigned",
            ))).scalar_one_or_none()
            assert notice is not None


@pytest.mark.asyncio
async def test_lawyer_registration_requires_bar_enrollment_number(gallery_context):
    email = f"new-lawyer-{uuid.uuid4().hex}@example.com"
    body = {
        "name": "New Legal Professional", "email": email, "phone": "08000000009",
        "password": "StrongPass123!", "role": "lawyer", "specializations": ["Property law"],
    }
    async with database.AsyncSessionLocal() as db:
        await db.execute(delete(models.AuthRateLimit).where(models.AuthRateLimit.key.like("public:register:%")))
        await db.commit()
    async with AsyncClient(transport=ASGITransport(app=main.app), base_url="http://test") as client:
        missing = await client.post("/auth/register", json=body)
        assert missing.status_code == 422
        body["bar_enrollment_number"] = "NBA-TEST-" + uuid.uuid4().hex[:12]
        created = await client.post("/auth/register", json=body)
        assert created.status_code == 201, created.text
        assert created.json()["bar_enrollment_number"] == body["bar_enrollment_number"].upper()
        duplicate_body = {**body, "name": "Duplicate Lawyer", "email": f"duplicate-{uuid.uuid4().hex}@example.com", "phone": "08000000011", "bar_enrollment_number": body["bar_enrollment_number"].lower()}
        duplicate = await client.post("/auth/register", json=duplicate_body)
        assert duplicate.status_code == 409
        async with database.AsyncSessionLocal() as db:
            await db.execute(delete(models.User).where(models.User.id == created.json()["id"]))
            await db.commit()


@pytest.mark.asyncio
async def test_public_legal_leads_are_rate_limited(gallery_context):
    async with AsyncClient(transport=ASGITransport(app=main.app), base_url="http://test") as client:
        responses = []
        for index in range(6):
            responses.append(await client.post("/legal-requests/", json={
                "name": "Rate Limit Test", "phone": f"0800001{index:04d}",
                "service_type": "Title Verification", "message": "Rate limit integration test",
            }))
        assert all(response.status_code == 201 for response in responses[:5])
        assert responses[5].status_code == 429
        assert "Retry-After" in responses[5].headers
    async with database.AsyncSessionLocal() as db:
        await db.execute(delete(models.Notification).where(models.Notification.notification_type == "legal_request"))
        await db.execute(delete(models.LegalRequest).where(models.LegalRequest.name == "Rate Limit Test"))
        await db.execute(delete(models.AuthRateLimit).where(models.AuthRateLimit.key.like("public:legal:%")))
        await db.commit()


@pytest.mark.asyncio
async def test_api_security_headers_and_credentialed_cors(gallery_context):
    async with AsyncClient(transport=ASGITransport(app=main.app), base_url="http://test") as client:
        response = await client.get("/lawyers/", headers={"Origin": "http://localhost:5173"})
        assert response.status_code == 200
        assert response.headers["access-control-allow-origin"] == "http://localhost:5173"
        assert response.headers["access-control-allow-credentials"] == "true"
        assert response.headers["x-content-type-options"] == "nosniff"
        assert response.headers["x-frame-options"] == "DENY"
        auth = await client.post("/auth/refresh", headers={"Origin": "http://localhost:5173"})
        assert auth.status_code == 401
        assert auth.headers["cache-control"] == "no-store"


@pytest.mark.asyncio
async def test_agent_property_moderation_and_inspection_lifecycle(gallery_context):
    context = gallery_context
    owner_headers = {"Authorization": f"Bearer {context['owner_token']}"}
    other_headers = {"Authorization": f"Bearer {context['other_token']}"}
    admin_headers = {"Authorization": f"Bearer {context['admin_token']}"}
    body = {
        "title": "Workflow Integration Listing", "description": "A property created in the integration test.",
        "price": 12500000, "property_type": "rent", "bedrooms": 2, "bathrooms": 1,
        "neighborhood": "Bodija", "address": "10 Test Avenue, Ibadan, Nigeria",
    }
    async with AsyncClient(transport=ASGITransport(app=main.app), base_url="http://test") as client:
        created = await client.post("/properties/", headers=owner_headers, json=body)
        assert created.status_code == 201, created.text
        property_id = created.json()["id"]
        assert created.json()["agent_id"] == context["owner"].id
        assert created.json()["status"] == "pending" and created.json()["is_verified"] is False
        forbidden = await client.patch(f"/properties/{property_id}", headers=other_headers, json={"title": "Hijacked"})
        assert forbidden.status_code == 403
        forbidden_moderation = await client.patch(f"/properties/{property_id}", headers=owner_headers, json={"status": "approved"})
        assert forbidden_moderation.status_code == 403
        edited = await client.patch(f"/properties/{property_id}", headers=owner_headers, json={"title": "Updated Workflow Listing"})
        assert edited.status_code == 200 and edited.json()["title"] == "Updated Workflow Listing"
        approved = await client.patch(f"/properties/{property_id}", headers=admin_headers, json={"status": "approved", "is_verified": True})
        assert approved.status_code == 200 and approved.json()["status"] == "approved"
        public_list = await client.get("/properties/")
        assert property_id in [item["id"] for item in public_list.json()]
        async with database.AsyncSessionLocal() as db:
            await db.execute(delete(models.AuthRateLimit).where(models.AuthRateLimit.key.like("public:inspection:%")))
            await db.commit()
        inspection = await client.post(f"/properties/{property_id}/inspections", json={
            "name": "Prospective Tenant", "phone": "08000002222", "email": "tenant@example.com",
            "preferred_date": "2027-01-10 afternoon", "message": "Please confirm availability.",
        })
        assert inspection.status_code == 201, inspection.text
        inspection_id = inspection.json()["id"]
        owner_list = await client.get("/agent/inspections/", headers=owner_headers)
        other_list = await client.get("/agent/inspections/", headers=other_headers)
        assert inspection_id in [item["id"] for item in owner_list.json()]
        assert other_list.json() == []
        denied = await client.patch(f"/inspections/{inspection_id}", headers=other_headers, json={"status": "confirmed"})
        assert denied.status_code == 403
        confirmed = await client.patch(f"/inspections/{inspection_id}", headers=owner_headers, json={"status": "confirmed"})
        assert confirmed.status_code == 200 and confirmed.json()["status"] == "confirmed"
        completed = await client.patch(f"/inspections/{inspection_id}", headers=owner_headers, json={"status": "completed"})
        assert completed.status_code == 200 and completed.json()["status"] == "completed"
        closed = await client.patch(f"/inspections/{inspection_id}", headers=owner_headers, json={"status": "cancelled"})
        assert closed.status_code == 409
        admin_update = await client.patch(f"/inspections/{inspection_id}", headers=admin_headers, json={"status": "cancelled"})
        assert admin_update.status_code == 200
        async with database.AsyncSessionLocal() as db:
            notice = (await db.execute(select(models.Notification).where(
                models.Notification.user_id == context["owner"].id,
                models.Notification.notification_type == "inspection_status",
            ))).scalar_one_or_none()
            assert notice is not None
        denied_delete = await client.delete(f"/properties/{property_id}", headers=other_headers)
        assert denied_delete.status_code == 403
        deleted = await client.delete(f"/properties/{property_id}", headers=owner_headers)
        assert deleted.status_code == 204
        missing_public = await client.get(f"/properties/{property_id}")
        assert missing_public.status_code == 404


@pytest.mark.asyncio
async def test_health_liveness_and_readiness(gallery_context):
    async with AsyncClient(transport=ASGITransport(app=main.app), base_url="http://test") as client:
        live = await client.get("/health/live")
        ready = await client.get("/health/ready")
        assert live.status_code == 200 and live.json() == {"status": "ok"}
        assert ready.status_code == 200 and ready.json() == {"status": "ready"}
