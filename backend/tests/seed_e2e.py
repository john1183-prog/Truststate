"""Seed a public listing for the isolated full-stack browser test database."""
import asyncio
import uuid
import sys
import os
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import database
import models
import security
from sqlalchemy import select


async def seed() -> None:
    suffix = uuid.uuid4().hex[:10]
    admin_email = os.getenv("E2E_ADMIN_EMAIL", "").strip().lower()
    admin_password = os.getenv("E2E_ADMIN_PASSWORD", "")
    if not admin_email or len(admin_password) < 12:
        raise RuntimeError("E2E_ADMIN_EMAIL and a 12+ character E2E_ADMIN_PASSWORD are required")

    async with database.AsyncSessionLocal() as db:
        existing_admin = await db.execute(select(models.User).where(models.User.email == admin_email))
        if existing_admin.scalar_one_or_none() is None:
            db.add(models.User(
                role=models.RoleEnum.admin,
                name="CI Test Administrator",
                email=admin_email,
                phone="08000000099",
                password_hash=security.hash_password(admin_password),
                is_active=True,
                is_verified=True,
                token_version=1,
            ))
        agent = models.User(
            role=models.RoleEnum.agent,
            name="CI Public Agent",
            email=f"ci-public-agent-{suffix}@example.com",
            phone="080" + "".join(str(int(character, 16) % 10) for character in suffix[:8]),
            password_hash="not-used-by-browser-tests",
            is_active=True,
            is_verified=True,
            token_version=1,
        )
        db.add(agent)
        await db.flush()
        property_record = models.Property(
            agent_id=agent.id,
            title="CI Public Listing",
            description="A public property used to verify saved-list functionality.",
            price=12500000,
            property_type=models.PropertyTypeEnum.rent,
            bedrooms=2,
            bathrooms=1,
            neighborhood="Bodija",
            address="12 CI Test Avenue, Ibadan, Nigeria",
            status=models.PropertyStatusEnum.approved,
            is_verified=True,
        )
        db.add(property_record)
        await db.commit()


if __name__ == "__main__":
    asyncio.run(seed())
