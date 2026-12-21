import os
import sys
import uuid
from datetime import datetime, timedelta, timezone
from urllib.parse import parse_qs, urlparse

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import delete, select

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

import auth_router
import database
import main
import models
import security


@pytest_asyncio.fixture
async def reset_user():
    async with main.app.router.lifespan_context(main.app):
        async with database.AsyncSessionLocal() as db:
            suffix = uuid.uuid4().hex
            user = models.User(
                role=models.RoleEnum.seeker,
                name="Password Reset Test User",
                email=f"reset-{suffix}@example.com",
                phone=f"08{suffix[:9]}",
                password_hash=security.hash_password("OldPassword123!"),
                is_active=True,
                is_verified=False,
                token_version=1,
            )
            db.add(user)
            await db.commit()
            await db.refresh(user)
            user_id = user.id
            email = user.email

            yield {"user_id": user_id, "email": email}

            await db.execute(delete(models.PasswordResetToken).where(models.PasswordResetToken.user_id == user_id))
            await db.execute(delete(models.AuthSession).where(models.AuthSession.user_id == user_id))
            await db.execute(delete(models.User).where(models.User.id == user_id))
            await db.execute(delete(models.AuthRateLimit).where(models.AuthRateLimit.key.like("password-reset:%")))
            await db.commit()


@pytest.mark.asyncio
async def test_password_reset_is_single_use_and_revokes_sessions(reset_user, monkeypatch):
    sent = {}

    async def fake_send(recipient: str, reset_url: str):
        sent["recipient"] = recipient
        sent["url"] = reset_url

    monkeypatch.setattr(auth_router.email_service, "is_configured", lambda: True)
    monkeypatch.setattr(auth_router.email_service, "send_password_reset_email", fake_send)

    async with database.AsyncSessionLocal() as db:
        user = await db.get(models.User, reset_user["user_id"])
        db.add(models.AuthSession(
            user_id=user.id,
            token_hash=security.hash_refresh_token("existing-refresh-session"),
            expires_at=datetime.now(timezone.utc) + timedelta(days=7),
        ))
        await db.commit()

    async with AsyncClient(transport=ASGITransport(app=main.app), base_url="http://test") as client:
        requested = await client.post(
            "/auth/password-reset/request",
            json={"email": reset_user["email"]},
        )
        assert requested.status_code == 202, requested.text
        assert sent["recipient"] == reset_user["email"]
        token = parse_qs(urlparse(sent["url"]).query)["token"][0]

        confirmed = await client.post(
            "/auth/password-reset/confirm",
            json={"token": token, "new_password": "NewPassword456!"},
        )
        assert confirmed.status_code == 200, confirmed.text

        replay = await client.post(
            "/auth/password-reset/confirm",
            json={"token": token, "new_password": "AnotherPassword789!"},
        )
        assert replay.status_code == 400

    async with database.AsyncSessionLocal() as db:
        user = await db.get(models.User, reset_user["user_id"])
        assert security.verify_password("NewPassword456!", user.password_hash)
        assert not security.verify_password("OldPassword123!", user.password_hash)
        assert user.token_version == 2
        sessions = await db.execute(select(models.AuthSession).where(models.AuthSession.user_id == user.id))
        assert sessions.scalars().all() == []
        token_row = await db.execute(
            select(models.PasswordResetToken).where(models.PasswordResetToken.user_id == user.id)
        )
        assert token_row.scalar_one().consumed_at is not None


@pytest.mark.asyncio
async def test_password_reset_request_does_not_reveal_unknown_accounts(monkeypatch):
    sent = []

    async def fake_send(recipient: str, reset_url: str):
        sent.append(recipient)

    monkeypatch.setattr(auth_router.email_service, "is_configured", lambda: True)
    monkeypatch.setattr(auth_router.email_service, "send_password_reset_email", fake_send)

    async with main.app.router.lifespan_context(main.app):
        async with AsyncClient(transport=ASGITransport(app=main.app), base_url="http://test") as client:
            response = await client.post(
                "/auth/password-reset/request",
                json={"email": f"missing-{uuid.uuid4().hex}@example.com"},
            )
        assert response.status_code == 202
        assert "If an active account exists" in response.json()["message"]
        assert sent == []
