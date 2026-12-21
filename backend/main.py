from contextlib import asynccontextmanager
from fastapi import FastAPI, Depends, HTTPException, status, UploadFile, File, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from starlette.concurrency import run_in_threadpool
from sqlalchemy import text, func, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from sqlalchemy.orm import selectinload
from typing import List, Optional
import os
import logging

logger = logging.getLogger(__name__)

import models
import schemas
import database
import cloudinary_utils
import security
from auth_router import router as auth_router

@asynccontextmanager
async def lifespan(app: FastAPI):
    async with database.engine.begin() as conn:
        # Create users first so auth_sessions can reference it on an empty database.
        await conn.run_sync(
            lambda sync_conn: models.User.__table__.create(sync_conn, checkfirst=True)
        )

        # Idempotently add the lawyer role to databases created before Legal Services.
        await conn.execute(text("""
            DO $$
            BEGIN
                IF EXISTS (SELECT 1 FROM pg_type WHERE typname = 'roleenum') THEN
                    ALTER TYPE roleenum ADD VALUE IF NOT EXISTS 'lawyer';
                END IF;
            END
            $$;
        """))
        await conn.execute(text("ALTER TABLE IF EXISTS users ADD COLUMN IF NOT EXISTS specializations VARCHAR;"))
        await conn.execute(text("ALTER TABLE IF EXISTS users ADD COLUMN IF NOT EXISTS bio VARCHAR;"))
        await conn.execute(text("ALTER TABLE IF EXISTS users ADD COLUMN IF NOT EXISTS years_of_experience INTEGER;"))
        await conn.execute(text("ALTER TABLE IF EXISTS users ADD COLUMN IF NOT EXISTS bar_enrollment_number VARCHAR(80);"))
        await conn.execute(text("CREATE UNIQUE INDEX IF NOT EXISTS ix_users_bar_enrollment_number ON users (bar_enrollment_number) WHERE bar_enrollment_number IS NOT NULL;"))
        await conn.execute(text("ALTER TABLE IF EXISTS users ADD COLUMN IF NOT EXISTS password_hash VARCHAR;"))
        await conn.execute(text("ALTER TABLE IF EXISTS users ADD COLUMN IF NOT EXISTS token_version INTEGER DEFAULT 1;"))
        await conn.execute(text("UPDATE users SET token_version = 1 WHERE token_version IS NULL;"))

        # asyncpg prepares each statement separately; do not batch multiple DDL
        # commands into one text() execution.
        await conn.execute(text("""
            CREATE TABLE IF NOT EXISTS auth_sessions (
                id SERIAL PRIMARY KEY,
                user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                token_hash VARCHAR(64) NOT NULL UNIQUE,
                expires_at TIMESTAMPTZ NOT NULL,
                consumed BOOLEAN NOT NULL DEFAULT FALSE,
                consumed_at TIMESTAMPTZ,
                created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
            )
        """))
        await conn.execute(text("CREATE INDEX IF NOT EXISTS ix_auth_sessions_user_id ON auth_sessions (user_id)"))
        await conn.execute(text("CREATE INDEX IF NOT EXISTS ix_auth_sessions_expires_at ON auth_sessions (expires_at)"))
        await conn.execute(text("""
            CREATE TABLE IF NOT EXISTS auth_rate_limits (
                id SERIAL PRIMARY KEY,
                key VARCHAR(255) NOT NULL UNIQUE,
                attempts INTEGER NOT NULL DEFAULT 1,
                window_start TIMESTAMPTZ NOT NULL DEFAULT NOW()
            )
        """))

        # Create remaining tables after users and compatibility patches exist.
        await conn.run_sync(models.Base.metadata.create_all)

    # Retire only exact legacy demo identities created by older startup seeding.
    # Preserve rows and relationships, but never present fictional professionals
    # as verified or allow their known demo credentials to authenticate.
    async with database.AsyncSessionLocal() as session:
        legacy_demos = await session.execute(
            select(models.User).where(
                models.User.email.in_([
                    "agent@trustestate.ng",
                    "adeleke.legal@trustestate.ng",
                ])
            )
        )
        changed = False
        for demo_user in legacy_demos.scalars().all():
            is_known_demo = (
                demo_user.email == "agent@trustestate.ng"
                and demo_user.name == "Demo Agent"
                and demo_user.role == models.RoleEnum.agent
            ) or (
                demo_user.email == "adeleke.legal@trustestate.ng"
                and demo_user.name == "Barrister Tunde Adeleke"
                and demo_user.role == models.RoleEnum.lawyer
            )
            if is_known_demo:
                if demo_user.is_active or demo_user.is_verified:
                    demo_user.is_active = False
                    demo_user.is_verified = False
                    demo_user.token_version = (demo_user.token_version or 0) + 1
                    changed = True
                await session.execute(
                    text("DELETE FROM auth_sessions WHERE user_id = :user_id"),
                    {"user_id": demo_user.id},
                )
                changed = True
                # Listings attributed to a fabricated agent must not remain
                # publicly approved or marked verified after retiring that identity.
                if demo_user.role == models.RoleEnum.agent:
                    listing_result = await session.execute(
                        update(models.Property)
                        .where(models.Property.agent_id == demo_user.id)
                        .values(
                            status=models.PropertyStatusEnum.pending,
                            is_verified=False,
                        )
                    )
                    if listing_result.rowcount:
                        changed = True
        if changed:
            await session.commit()

    yield
    # Nothing to clean up on shutdown — NullPool holds no persistent connections,
    # and Vercel only gives shutdown handlers ~500ms anyway.

app = FastAPI(title="Trust Estate MVP API", lifespan=lifespan)

# CORS configuration for cross-origin frontend communication with credentials
allowed_origins_env = os.getenv("ALLOWED_ORIGINS", "")
allowed_origins = [o.strip() for o in allowed_origins_env.split(",") if o.strip()]
if "*" in allowed_origins:
    raise RuntimeError("ALLOWED_ORIGINS must contain explicit origins when credentials are enabled")
if not allowed_origins:
    if os.getenv("VERCEL_ENV") == "production" or os.getenv("ENVIRONMENT", "").lower() == "production":
        raise RuntimeError("ALLOWED_ORIGINS is mandatory in production")
    allowed_origins = ["http://localhost:5173"]

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router)


@app.get("/health/live", tags=["Health"])
async def health_live():
    return {"status": "ok"}


@app.get("/health/ready", tags=["Health"])
async def health_ready(db: AsyncSession = Depends(database.get_db)):
    try:
        await db.execute(text("SELECT 1"))
    except Exception:
        raise HTTPException(status_code=503, detail="Service is not ready")
    return {"status": "ready"}


@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
    response.headers.setdefault("X-Permitted-Cross-Domain-Policies", "none")
    if os.getenv("VERCEL") == "1" or os.getenv("VERCEL_ENV") == "production":
        response.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
    if request.url.path.startswith("/auth/"):
        response.headers["Cache-Control"] = "no-store"
        response.headers["Pragma"] = "no-cache"
    return response

# --- Users Routes ---

@app.get("/users/", response_model=List[schemas.UserRead])
async def list_users(
    role: Optional[schemas.RoleEnum] = Query(None),
    current_user: models.User = Depends(security.require_admin),
    db: AsyncSession = Depends(database.get_db),
):
    """Admin route: lists users, optionally filtered by role (e.g. agents, lawyers)."""
    query = select(models.User)
    if role:
        query = query.where(models.User.role == role)
    query = query.order_by(models.User.created_at.desc())
    result = await db.execute(query)
    return result.scalars().all()

@app.get("/users/{user_id}", response_model=schemas.UserRead)
async def get_user(
    user_id: int,
    current_user: models.User = Depends(security.get_current_user),
    db: AsyncSession = Depends(database.get_db),
):
    """Fetches a single user by id (admin or self)."""
    if current_user.role != models.RoleEnum.admin and current_user.id != user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to view this user profile",
        )
    result = await db.execute(select(models.User).where(models.User.id == user_id))
    db_user = result.scalar_one_or_none()
    if not db_user:
        raise HTTPException(status_code=404, detail="User not found")
    return db_user

@app.patch("/users/{user_id}", response_model=schemas.UserRead)
async def update_user(
    user_id: int,
    user_in: schemas.UserUpdate,
    current_user: models.User = Depends(security.require_admin),
    db: AsyncSession = Depends(database.get_db),
):
    """Admin route: verify or suspend/reactivate a user (e.g. an agent or lawyer)."""
    result = await db.execute(select(models.User).where(models.User.id == user_id))
    db_user = result.scalar_one_or_none()
    if not db_user:
        raise HTTPException(status_code=404, detail="User not found")

    update_data = user_in.model_dump(exclude_unset=True)
    if "bar_enrollment_number" in update_data:
        update_data["bar_enrollment_number"] = (update_data["bar_enrollment_number"] or "").strip().upper() or None
        enrollment_number = update_data["bar_enrollment_number"]
        if enrollment_number:
            duplicate = await db.execute(select(models.User.id).where(
                models.User.bar_enrollment_number == enrollment_number,
                models.User.id != user_id,
            ))
            if duplicate.scalar_one_or_none():
                raise HTTPException(status_code=409, detail="This Bar enrollment number is already registered")
    if db_user.role == models.RoleEnum.lawyer and update_data.get("is_verified") is True:
        enrollment_number = update_data.get("bar_enrollment_number", db_user.bar_enrollment_number)
        if not (enrollment_number or "").strip():
            raise HTTPException(status_code=422, detail="A Bar enrollment number is required before verifying a lawyer")
    if db_user.role == models.RoleEnum.lawyer and "bar_enrollment_number" in update_data and "is_verified" not in update_data:
        db_user.is_verified = False
    if "specializations" in update_data and isinstance(update_data["specializations"], list):
        update_data["specializations"] = ", ".join(update_data["specializations"])
    for field, value in update_data.items():
        setattr(db_user, field, value)
    await db.commit()
    await db.refresh(db_user)
    return db_user

# --- Properties Routes ---

@app.post("/properties/", response_model=schemas.PropertyRead, status_code=status.HTTP_201_CREATED)
async def create_property(
    property_in: schemas.PropertyCreate,
    current_user: models.User = Depends(security.require_agent),
    db: AsyncSession = Depends(database.get_db),
):
    """Creates a new property. Defaults to pending status. Ownership is strictly server-derived from current_user.id."""
    prop_data = property_in.model_dump()
    new_property = models.Property(**prop_data)
    new_property.agent_id = current_user.id
    new_property.status = models.PropertyStatusEnum.pending  # Enforce business rule
    new_property.is_verified = False
    db.add(new_property)

    admin_notification = models.Notification(
        user_id=None,
        recipient_role=models.RoleEnum.admin,
        notification_type="property_pending",
        title="New Property Pending Review",
        message=f'New listing "{new_property.title}" in {new_property.neighborhood} submitted for review.',
        link="/admin?tab=listings",
    )
    db.add(admin_notification)
    await db.commit()
    
    # Eagerly load images + agent (images will be empty on creation) before returning
    result = await db.execute(
        select(models.Property)
        .where(models.Property.id == new_property.id)
        .options(selectinload(models.Property.images), selectinload(models.Property.agent))
    )
    return result.scalar_one()

@app.get("/properties/", response_model=List[schemas.PropertyRead])
async def get_approved_properties(
    db: AsyncSession = Depends(database.get_db),
    neighborhood: Optional[str] = Query(None, description="Case-insensitive partial match"),
    property_type: Optional[schemas.PropertyTypeEnum] = Query(None),
    min_price: Optional[int] = Query(None, ge=0),
    max_price: Optional[int] = Query(None, ge=0),
    bedrooms: Optional[int] = Query(None, ge=0, description="Minimum number of bedrooms"),
    bathrooms: Optional[int] = Query(None, ge=0, description="Minimum number of bathrooms"),
    verified_only: bool = Query(False),
    sort: str = Query("newest", pattern="^(newest|price_asc|price_desc)$"),
):
    """Returns approved properties for public viewing, filtered and sorted server-side."""
    query = select(models.Property).where(models.Property.status == models.PropertyStatusEnum.approved)

    if neighborhood:
        query = query.where(models.Property.neighborhood.ilike(f"%{neighborhood}%"))
    if property_type:
        query = query.where(models.Property.property_type == property_type)
    if min_price is not None:
        query = query.where(models.Property.price >= min_price)
    if max_price is not None:
        query = query.where(models.Property.price <= max_price)
    if bedrooms is not None:
        query = query.where(models.Property.bedrooms >= bedrooms)
    if bathrooms is not None:
        query = query.where(models.Property.bathrooms >= bathrooms)
    if verified_only:
        query = query.where(models.Property.is_verified == True)

    if sort == "price_asc":
        query = query.order_by(models.Property.price.asc())
    elif sort == "price_desc":
        query = query.order_by(models.Property.price.desc())
    else:
        query = query.order_by(models.Property.created_at.desc())

    query = query.options(selectinload(models.Property.images), selectinload(models.Property.agent))
    result = await db.execute(query)
    return result.scalars().all()

@app.get("/properties/{property_id}", response_model=schemas.PropertyRead)
async def get_property(property_id: int, db: AsyncSession = Depends(database.get_db)):
    """Returns a single approved property by id and increments its view counter."""
    result = await db.execute(
        select(models.Property)
        .where(models.Property.id == property_id)
        .where(models.Property.status == models.PropertyStatusEnum.approved)
        .options(selectinload(models.Property.images), selectinload(models.Property.agent))
    )
    db_property = result.scalar_one_or_none()
    if not db_property:
        raise HTTPException(status_code=404, detail="Property not found")
    # Increment view counter
    db_property.views = (db_property.views or 0) + 1
    await db.commit()
    await db.refresh(db_property)
    return db_property

@app.get("/agent/properties/", response_model=List[schemas.PropertyRead])
async def get_agent_properties(
    current_user: models.User = Depends(security.require_agent),
    db: AsyncSession = Depends(database.get_db),
):
    """Returns all properties owned by the authenticated agent (across all moderation statuses)."""
    query = (
        select(models.Property)
        .where(models.Property.agent_id == current_user.id)
        .order_by(models.Property.created_at.desc())
        .options(selectinload(models.Property.images), selectinload(models.Property.agent))
    )
    result = await db.execute(query)
    return result.scalars().all()

@app.get("/admin/properties/", response_model=List[schemas.PropertyRead])
async def get_all_properties(
    status_filter: Optional[schemas.PropertyStatusEnum] = Query(None, alias="status"),
    current_user: models.User = Depends(security.require_admin),
    db: AsyncSession = Depends(database.get_db),
):
    """Admin route: returns all properties, optionally filtered by status."""
    query = select(models.Property)
    if status_filter:
        query = query.where(models.Property.status == status_filter)
    query = query.order_by(models.Property.created_at.desc())
    query = query.options(selectinload(models.Property.images), selectinload(models.Property.agent))
    result = await db.execute(query)
    return result.scalars().all()

@app.patch("/properties/{property_id}", response_model=schemas.PropertyRead)
async def update_property(
    property_id: int,
    property_in: schemas.PropertyUpdate,
    current_user: models.User = Depends(security.get_current_user),
    db: AsyncSession = Depends(database.get_db),
):
    """
    Update property.
    - Admin can update content, status, and is_verified.
    - Owning agent can update content fields only; cannot set status, is_verified, or change ownership.
    - Other users receive 403 Forbidden.
    """
    result = await db.execute(select(models.Property).where(models.Property.id == property_id))
    db_property = result.scalar_one_or_none()
    if not db_property:
        raise HTTPException(status_code=404, detail="Property not found")

    update_data = property_in.model_dump(exclude_unset=True)

    if current_user.role == models.RoleEnum.admin:
        for field, value in update_data.items():
            setattr(db_property, field, value)
    elif current_user.role == models.RoleEnum.agent and db_property.agent_id == current_user.id:
        if "status" in update_data or "is_verified" in update_data:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Agents are not permitted to modify listing status or verification state",
            )
        allowed_content_fields = {
            "title", "description", "price", "property_type",
            "bedrooms", "bathrooms", "neighborhood", "address"
        }
        for field, value in update_data.items():
            if field in allowed_content_fields:
                setattr(db_property, field, value)
    else:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to modify this property",
        )

    await db.commit()

    result = await db.execute(
        select(models.Property)
        .where(models.Property.id == property_id)
        .options(selectinload(models.Property.images), selectinload(models.Property.agent))
    )
    return result.scalar_one()

@app.delete("/properties/{property_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_property(
    property_id: int,
    current_user: models.User = Depends(security.get_current_user),
    db: AsyncSession = Depends(database.get_db),
):
    """Permanently deletes a property (images cascade automatically). Allowed for admin or owning agent."""
    result = await db.execute(
        select(models.Property)
        .where(models.Property.id == property_id)
        .options(selectinload(models.Property.images))
        .with_for_update()
    )
    db_property = result.scalar_one_or_none()
    if not db_property:
        raise HTTPException(status_code=404, detail="Property not found")

    is_admin = current_user.role == models.RoleEnum.admin
    is_owner = current_user.role == models.RoleEnum.agent and db_property.agent_id == current_user.id

    if not (is_admin or is_owner):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to delete this property",
        )

    image_urls = [image.cloudinary_url for image in db_property.images]
    await db.delete(db_property)
    await db.commit()

    for image_url in image_urls:
        try:
            if not await run_in_threadpool(cloudinary_utils.delete_image, image_url):
                logger.warning("Cloudinary cleanup was not confirmed for deleted property %s", property_id)
        except Exception as exc:
            logger.warning("Cloudinary cleanup failed for deleted property %s: %s", property_id, exc)

@app.post("/properties/{property_id}/images", response_model=schemas.PropertyImageRead, status_code=status.HTTP_201_CREATED)
async def upload_property_image(
    property_id: int,
    file: UploadFile = File(...),
    is_main: bool = False,
    current_user: models.User = Depends(security.get_current_user),
    db: AsyncSession = Depends(database.get_db),
):
    """Upload a property image for its owning agent or an admin."""
    # Check access before contacting Cloudinary, but do not hold a database lock
    # while the external upload is in progress.
    result = await db.execute(
        select(models.Property).where(models.Property.id == property_id)
    )
    db_property = result.scalar_one_or_none()
    if not db_property:
        raise HTTPException(status_code=404, detail="Property not found")

    def can_manage_property(property_row: models.Property) -> bool:
        return (
            current_user.role == models.RoleEnum.admin
            or (
                current_user.role == models.RoleEnum.agent
                and property_row.agent_id == current_user.id
            )
        )

    if not can_manage_property(db_property):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to upload images for this property",
        )

    try:
        image_url = await cloudinary_utils.upload_image(file)
    except cloudinary_utils.ImageUploadError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message)
    except Exception as exc:
        logger.error("Cloudinary image upload failed for property %s: %s", property_id, exc)
        raise HTTPException(status_code=503, detail="Image upload service is unavailable")

    try:
        # Re-check under lock: the property may have been deleted or its owner
        # changed while Cloudinary was processing the file.
        locked_result = await db.execute(
            select(models.Property)
            .where(models.Property.id == property_id)
            .with_for_update()
        )
        locked_property = locked_result.scalar_one_or_none()
        if not locked_property:
            raise HTTPException(status_code=404, detail="Property not found")
        if not can_manage_property(locked_property):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Not authorized to upload images for this property",
            )

        existing_result = await db.execute(
            select(models.PropertyImage).where(
                models.PropertyImage.property_id == property_id
            )
        )
        existing_images = existing_result.scalars().all()
        make_main = is_main or not any(image.is_main for image in existing_images)
        if make_main:
            for existing_image in existing_images:
                existing_image.is_main = False

        new_image = models.PropertyImage(
            property_id=property_id,
            cloudinary_url=image_url,
            is_main=make_main,
        )
        db.add(new_image)
        await db.flush()
        await db.refresh(new_image)
        await db.commit()
        return new_image
    except HTTPException:
        await db.rollback()
        try:
            if not await run_in_threadpool(cloudinary_utils.delete_image, image_url):
                logger.warning(
                    "Cloudinary cleanup was not confirmed after rejected upload for property %s",
                    property_id,
                )
        except Exception as cleanup_exc:
            logger.warning(
                "Cloudinary cleanup failed after rejected upload for property %s: %s",
                property_id,
                cleanup_exc,
            )
        raise
    except Exception as exc:
        await db.rollback()
        try:
            if not await run_in_threadpool(cloudinary_utils.delete_image, image_url):
                logger.warning(
                    "Cloudinary cleanup was not confirmed after failed image save for property %s",
                    property_id,
                )
        except Exception as cleanup_exc:
            logger.warning(
                "Cloudinary cleanup failed after image save error for property %s: %s",
                property_id,
                cleanup_exc,
            )
        logger.error(
            "Property image metadata could not be saved for property %s: %s",
            property_id,
            exc,
        )
        raise HTTPException(
            status_code=500,
            detail="Image could not be saved. Please retry.",
        )

@app.put(
    "/properties/{property_id}/images/{image_id}/main",
    response_model=schemas.PropertyImageRead,
)
async def set_main_property_image(
    property_id: int,
    image_id: int,
    current_user: models.User = Depends(security.get_current_user),
    db: AsyncSession = Depends(database.get_db),
):
    """Set one image as the main image for a property owned by the caller or managed by an admin."""
    property_result = await db.execute(
        select(models.Property).where(models.Property.id == property_id).with_for_update()
    )
    db_property = property_result.scalar_one_or_none()
    if not db_property:
        raise HTTPException(status_code=404, detail="Property not found")

    if not (
        current_user.role == models.RoleEnum.admin
        or (current_user.role == models.RoleEnum.agent and db_property.agent_id == current_user.id)
    ):
        raise HTTPException(status_code=403, detail="Not authorized to manage images for this property")

    image_result = await db.execute(
        select(models.PropertyImage).where(
            models.PropertyImage.id == image_id,
            models.PropertyImage.property_id == property_id,
        )
    )
    target_image = image_result.scalar_one_or_none()
    if not target_image:
        raise HTTPException(status_code=404, detail="Property image not found")

    images_result = await db.execute(
        select(models.PropertyImage).where(models.PropertyImage.property_id == property_id)
    )
    for image in images_result.scalars().all():
        image.is_main = image.id == image_id

    await db.commit()
    await db.refresh(target_image)
    return target_image


@app.delete(
    "/properties/{property_id}/images/{image_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_property_image(
    property_id: int,
    image_id: int,
    current_user: models.User = Depends(security.get_current_user),
    db: AsyncSession = Depends(database.get_db),
):
    """Delete a property image; only the owning agent or an admin may manage it."""
    property_result = await db.execute(
        select(models.Property).where(models.Property.id == property_id).with_for_update()
    )
    db_property = property_result.scalar_one_or_none()
    if not db_property:
        raise HTTPException(status_code=404, detail="Property not found")

    if not (
        current_user.role == models.RoleEnum.admin
        or (current_user.role == models.RoleEnum.agent and db_property.agent_id == current_user.id)
    ):
        raise HTTPException(status_code=403, detail="Not authorized to manage images for this property")

    image_result = await db.execute(
        select(models.PropertyImage).where(
            models.PropertyImage.id == image_id,
            models.PropertyImage.property_id == property_id,
        )
    )
    image = image_result.scalar_one_or_none()
    if not image:
        raise HTTPException(status_code=404, detail="Property image not found")

    cloudinary_url = image.cloudinary_url
    await db.delete(image)
    await db.flush()

    remaining_result = await db.execute(
        select(models.PropertyImage)
        .where(models.PropertyImage.property_id == property_id)
        .order_by(models.PropertyImage.id.asc())
    )
    remaining_images = remaining_result.scalars().all()
    if remaining_images and not any(item.is_main for item in remaining_images):
        remaining_images[0].is_main = True

    await db.commit()

    # The database remains authoritative if Cloudinary is temporarily unavailable.
    # Log a cleanup failure so the orphaned asset can be reconciled operationally.
    try:
        if not await run_in_threadpool(cloudinary_utils.delete_image, cloudinary_url):
            logger.warning("Cloudinary asset cleanup was not confirmed for property image %s", image_id)
    except Exception as exc:
        logger.warning("Cloudinary asset cleanup failed for property image %s: %s", image_id, exc)


# --- Inspection Request Routes ("Schedule a View" / Enquiries) ---

@app.post(
    "/properties/{property_id}/inspections",
    response_model=schemas.InspectionRequestRead,
    status_code=status.HTTP_201_CREATED,
)
async def create_inspection_request(
    property_id: int,
    request_in: schemas.InspectionRequestCreate,
    request: Request,
    db: AsyncSession = Depends(database.get_db),
):
    """Public route: a seeker requests to schedule a view of an approved property."""
    client_ip = security.get_client_ip(request)
    phone = "".join(character for character in request_in.phone if character.isdigit())
    await security.consume_rate_limit(security.rate_limit_key("public:inspection:ip", client_ip), 10, 60, db)
    await security.consume_rate_limit(security.rate_limit_key("public:inspection:phone", phone), 3, 60, db)
    result = await db.execute(
        select(models.Property)
        .where(models.Property.id == property_id)
        .where(models.Property.status == models.PropertyStatusEnum.approved)
    )
    db_property = result.scalar_one_or_none()
    if not db_property:
        raise HTTPException(status_code=404, detail="Property not found")

    new_request = models.InspectionRequest(property_id=property_id, **request_in.model_dump())
    db.add(new_request)

    agent_notification = models.Notification(
        user_id=db_property.agent_id,
        recipient_role=None,
        notification_type="inspection_request",
        title="New Inspection Request",
        message=f'A viewing was requested for "{db_property.title}" on {request_in.preferred_date}.',
        link="/agent",
    )
    db.add(agent_notification)
    await db.commit()

    result = await db.execute(
        select(models.InspectionRequest)
        .where(models.InspectionRequest.id == new_request.id)
        .options(selectinload(models.InspectionRequest.property))
    )
    return result.scalar_one()

@app.get("/agent/inspections/", response_model=List[schemas.InspectionRequestRead])
async def list_agent_inspections(
    status_filter: Optional[schemas.InspectionStatusEnum] = Query(None, alias="status"),
    current_user: models.User = Depends(security.require_agent),
    db: AsyncSession = Depends(database.get_db),
):
    """Agent route: lists inspection requests for properties belonging to the authenticated agent."""
    query = (
        select(models.InspectionRequest)
        .join(models.Property, models.InspectionRequest.property_id == models.Property.id)
        .where(models.Property.agent_id == current_user.id)
    )
    if status_filter:
        query = query.where(models.InspectionRequest.status == status_filter)
    query = query.order_by(models.InspectionRequest.created_at.desc())
    query = query.options(selectinload(models.InspectionRequest.property))
    result = await db.execute(query)
    return result.scalars().all()

@app.get("/admin/inspections/", response_model=List[schemas.InspectionRequestRead])
async def list_inspection_requests(
    status_filter: Optional[schemas.InspectionStatusEnum] = Query(None, alias="status"),
    current_user: models.User = Depends(security.require_admin),
    db: AsyncSession = Depends(database.get_db),
):
    """Admin route: lists all schedule-a-view requests, optionally filtered by status."""
    query = select(models.InspectionRequest)
    if status_filter:
        query = query.where(models.InspectionRequest.status == status_filter)
    query = query.order_by(models.InspectionRequest.created_at.desc())
    query = query.options(selectinload(models.InspectionRequest.property))
    result = await db.execute(query)
    return result.scalars().all()

@app.patch("/inspections/{inspection_id}", response_model=schemas.InspectionRequestRead)
async def update_inspection_request(
    inspection_id: int,
    request_in: schemas.InspectionRequestUpdate,
    current_user: models.User = Depends(security.get_current_user),
    db: AsyncSession = Depends(database.get_db),
):
    """
    Update inspection request status.
    Permitted callers:
    - Admin: can update any inspection request
    - Owning Agent: can update inspection requests for properties they own
    """
    result = await db.execute(
        select(models.InspectionRequest)
        .where(models.InspectionRequest.id == inspection_id)
        .options(selectinload(models.InspectionRequest.property))
        .with_for_update()
    )
    db_request = result.scalar_one_or_none()
    if not db_request:
        raise HTTPException(status_code=404, detail="Inspection request not found")

    is_admin = current_user.role == models.RoleEnum.admin
    is_owner = (
        current_user.role == models.RoleEnum.agent
        and db_request.property is not None
        and db_request.property.agent_id == current_user.id
    )

    if not (is_admin or is_owner):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to update this inspection request",
        )

    if is_owner:
        allowed_transitions = {
            models.InspectionStatusEnum.pending: {
                models.InspectionStatusEnum.confirmed,
                models.InspectionStatusEnum.cancelled,
            },
            models.InspectionStatusEnum.confirmed: {
                models.InspectionStatusEnum.completed,
                models.InspectionStatusEnum.cancelled,
            },
        }
        if request_in.status not in allowed_transitions.get(db_request.status, set()):
            raise HTTPException(status_code=409, detail="This inspection is closed or cannot make that transition")

    previous_status = db_request.status
    db_request.status = request_in.status
    if is_admin and previous_status != request_in.status and db_request.property is not None:
        db.add(models.Notification(
            user_id=db_request.property.agent_id,
            recipient_role=None,
            notification_type="inspection_status",
            title="Inspection Request Updated",
            message=f"An inspection request for {db_request.property.title} was marked {request_in.status.value}.",
            link="/agent",
        ))
    await db.commit()

    result = await db.execute(
        select(models.InspectionRequest)
        .where(models.InspectionRequest.id == inspection_id)
        .options(selectinload(models.InspectionRequest.property))
    )
    return result.scalar_one()

# --- Legal Services Routes ---

@app.get("/lawyers/", response_model=List[schemas.LawyerPublicRead])
async def list_lawyers(
    specialization: Optional[str] = Query(None, description="Filter by specialization tag"),
    db: AsyncSession = Depends(database.get_db),
):
    """Public route: lists active, verified lawyers for legal services discovery."""
    query = (
        select(models.User)
        .where(models.User.role == models.RoleEnum.lawyer)
        .where(models.User.is_active == True)
        .where(models.User.is_verified == True)
    )
    if specialization:
        query = query.where(models.User.specializations.ilike(f"%{specialization}%"))
    query = query.order_by(models.User.created_at.desc())
    result = await db.execute(query)
    return result.scalars().all()

@app.post(
    "/legal-requests/",
    response_model=schemas.LegalRequestRead,
    status_code=status.HTTP_201_CREATED,
)
async def create_legal_request(
    request_in: schemas.LegalRequestCreate,
    request: Request,
    db: AsyncSession = Depends(database.get_db),
):
    """Public route: submit a legal service inquiry or lead."""
    client_ip = security.get_client_ip(request)
    phone = "".join(character for character in request_in.phone if character.isdigit())
    await security.consume_rate_limit(security.rate_limit_key("public:legal:ip", client_ip), 5, 60, db)
    await security.consume_rate_limit(security.rate_limit_key("public:legal:phone", phone), 3, 60, db)
    # If a specific lawyer is targeted, verify the lawyer exists, is active, and verified
    if request_in.lawyer_id is not None:
        res = await db.execute(
            select(models.User)
            .where(models.User.id == request_in.lawyer_id)
            .where(models.User.role == models.RoleEnum.lawyer)
            .where(models.User.is_active == True)
            .where(models.User.is_verified == True)
        )
        lawyer = res.scalar_one_or_none()
        if not lawyer:
            raise HTTPException(status_code=404, detail="Targeted lawyer not found or currently unavailable")

    new_request = models.LegalRequest(**request_in.model_dump())
    db.add(new_request)

    # Server-derived notification routing:
    # If assigned to a verified lawyer, notify that lawyer directly.
    # If unassigned, notify the admin pool.
    if new_request.lawyer_id is not None:
        lawyer_notification = models.Notification(
            user_id=new_request.lawyer_id,
            recipient_role=None,
            notification_type="legal_request",
            title="New Legal Service Request",
            message=f"A new client inquiry was submitted for {request_in.service_type}.",
            link="/lawyer",
        )
        db.add(lawyer_notification)
    else:
        admin_notification = models.Notification(
            user_id=None,
            recipient_role=models.RoleEnum.admin,
            notification_type="legal_request",
            title="New Legal Service Inquiry",
            message=f"New legal lead submitted for {request_in.service_type}.",
            link="/admin?tab=legal_requests",
        )
        db.add(admin_notification)
    await db.commit()

    result = await db.execute(
        select(models.LegalRequest)
        .where(models.LegalRequest.id == new_request.id)
        .options(selectinload(models.LegalRequest.lawyer))
    )
    return result.scalar_one()

@app.get("/lawyer/legal-requests/", response_model=List[schemas.LegalRequestRead])
async def list_lawyer_legal_requests(
    status_filter: Optional[schemas.LegalRequestStatusEnum] = Query(None, alias="status"),
    current_user: models.User = Depends(security.require_verified_lawyer),
    db: AsyncSession = Depends(database.get_db),
):
    """Lawyer route: lists legal service requests assigned to the authenticated verified lawyer."""
    query = (
        select(models.LegalRequest)
        .where(models.LegalRequest.lawyer_id == current_user.id)
    )
    if status_filter:
        query = query.where(models.LegalRequest.status == status_filter)
    query = query.order_by(models.LegalRequest.created_at.desc())
    query = query.options(selectinload(models.LegalRequest.lawyer))
    result = await db.execute(query)
    return result.scalars().all()

@app.get("/admin/legal-requests/", response_model=List[schemas.LegalRequestRead])
async def list_legal_requests(
    status_filter: Optional[schemas.LegalRequestStatusEnum] = Query(None, alias="status"),
    current_user: models.User = Depends(security.require_admin),
    db: AsyncSession = Depends(database.get_db),
):
    """Admin route: lists all legal service requests/leads, optionally filtered by status."""
    query = select(models.LegalRequest)
    if status_filter:
        query = query.where(models.LegalRequest.status == status_filter)
    query = query.order_by(models.LegalRequest.created_at.desc())
    query = query.options(selectinload(models.LegalRequest.lawyer))
    result = await db.execute(query)
    return result.scalars().all()

@app.patch("/admin/legal-requests/{request_id}", response_model=schemas.LegalRequestRead)
async def update_legal_request(
    request_id: int,
    request_in: schemas.LegalRequestUpdate,
    current_user: models.User = Depends(security.require_admin),
    db: AsyncSession = Depends(database.get_db),
):
    """Admin route: assign a verified lawyer and/or update a legal lead."""
    updates = request_in.model_dump(exclude_unset=True)
    if not updates:
        raise HTTPException(status_code=422, detail="At least one field must be provided")
    result = await db.execute(
        select(models.LegalRequest).where(models.LegalRequest.id == request_id).with_for_update()
    )
    db_request = result.scalar_one_or_none()
    if not db_request:
        raise HTTPException(status_code=404, detail="Legal request not found")

    if "lawyer_id" in updates:
        new_lawyer_id = updates["lawyer_id"]
        if new_lawyer_id is not None:
            lawyer_result = await db.execute(select(models.User).where(
                models.User.id == new_lawyer_id,
                models.User.role == models.RoleEnum.lawyer,
                models.User.is_active == True,
                models.User.is_verified == True,
            ))
            if not lawyer_result.scalar_one_or_none():
                raise HTTPException(status_code=404, detail="Verified active lawyer not found")
            if db_request.lawyer_id != new_lawyer_id:
                previous_lawyer_id = db_request.lawyer_id
                db_request.lawyer_id = new_lawyer_id
                if previous_lawyer_id is not None:
                    db.add(models.Notification(
                        user_id=previous_lawyer_id, recipient_role=None,
                        notification_type="legal_request_reassigned",
                        title="Legal Request Reassigned",
                        message=f"The inquiry for {db_request.service_type} has been moved to another lawyer.",
                        link="/lawyer",
                    ))
                db.add(models.Notification(
                    user_id=new_lawyer_id, recipient_role=None,
                    notification_type="legal_request_assigned",
                    title="Legal Request Assigned",
                    message=f"A client inquiry for {db_request.service_type} has been assigned to you.",
                    link="/lawyer",
                ))
        else:
            previous_lawyer_id = db_request.lawyer_id
            db_request.lawyer_id = None
            if previous_lawyer_id is not None:
                db.add(models.Notification(
                    user_id=previous_lawyer_id, recipient_role=None,
                    notification_type="legal_request_unassigned",
                    title="Legal Request Unassigned",
                    message=f"The inquiry for {db_request.service_type} is no longer assigned to you.",
                    link="/lawyer",
                ))

    if "status" in updates:
        previous_status = db_request.status
        db_request.status = updates["status"]
        if db_request.lawyer_id is not None and previous_status != db_request.status:
            db.add(models.Notification(
                user_id=db_request.lawyer_id, recipient_role=None,
                notification_type="legal_request_status_admin",
                title="Legal Request Status Updated",
                message=f"An administrator changed the {db_request.service_type} inquiry to {db_request.status.value}.",
                link="/lawyer",
            ))
    await db.commit()
    result = await db.execute(select(models.LegalRequest).where(
        models.LegalRequest.id == request_id
    ).options(selectinload(models.LegalRequest.lawyer)))
    return result.scalar_one()


@app.patch("/lawyer/legal-requests/{request_id}", response_model=schemas.LegalRequestRead)
async def update_lawyer_legal_request(
    request_id: int,
    request_in: schemas.LegalRequestLawyerUpdate,
    current_user: models.User = Depends(security.require_verified_lawyer),
    db: AsyncSession = Depends(database.get_db),
):
    """A verified lawyer may update only a lead assigned to their own account."""
    if request_in.status == models.LegalRequestStatusEnum.pending:
        raise HTTPException(status_code=422, detail="Lawyers cannot return a request to the pending queue")
    result = await db.execute(select(models.LegalRequest).where(
        models.LegalRequest.id == request_id,
        models.LegalRequest.lawyer_id == current_user.id,
    ).with_for_update())
    db_request = result.scalar_one_or_none()
    if not db_request:
        raise HTTPException(status_code=404, detail="Assigned legal request not found")
    allowed_transitions = {
        models.LegalRequestStatusEnum.pending: {
            models.LegalRequestStatusEnum.contacted,
            models.LegalRequestStatusEnum.cancelled,
        },
        models.LegalRequestStatusEnum.contacted: {
            models.LegalRequestStatusEnum.completed,
            models.LegalRequestStatusEnum.cancelled,
        },
    }
    if request_in.status not in allowed_transitions.get(db_request.status, set()):
        raise HTTPException(status_code=409, detail="This legal request is already closed or cannot make that transition")
    db_request.status = request_in.status
    db.add(models.Notification(
        user_id=None, recipient_role=models.RoleEnum.admin,
        notification_type="legal_request_status",
        title="Lawyer Updated a Legal Request",
        message=f"The assigned lawyer marked a {db_request.service_type} request as {request_in.status.value}.",
        link="/admin?tab=legal_requests",
    ))
    await db.commit()
    result = await db.execute(select(models.LegalRequest).where(
        models.LegalRequest.id == request_id
    ).options(selectinload(models.LegalRequest.lawyer)))
    return result.scalar_one()

# --- Notifications Routes ---

@app.get("/notifications/unread-count", response_model=schemas.NotificationUnreadCount)
async def get_user_unread_count(
    current_user: models.User = Depends(security.get_current_user),
    db: AsyncSession = Depends(database.get_db),
):
    """Returns unread notification count for the authenticated user."""
    result = await db.execute(
        select(func.count(models.Notification.id))
        .where(models.Notification.user_id == current_user.id)
        .where(models.Notification.is_read == False)
    )
    count = result.scalar_one() or 0
    return schemas.NotificationUnreadCount(unread_count=count)

@app.get("/notifications/", response_model=List[schemas.NotificationRead])
async def list_user_notifications(
    limit: int = Query(20, ge=1, le=100),
    current_user: models.User = Depends(security.get_current_user),
    db: AsyncSession = Depends(database.get_db),
):
    """Returns recent notifications for the authenticated user, newest first."""
    query = (
        select(models.Notification)
        .where(models.Notification.user_id == current_user.id)
        .order_by(models.Notification.created_at.desc())
        .limit(limit)
    )
    result = await db.execute(query)
    return result.scalars().all()

@app.get("/admin/notifications/unread-count", response_model=schemas.NotificationUnreadCount)
async def get_admin_unread_count(
    current_user: models.User = Depends(security.require_admin),
    db: AsyncSession = Depends(database.get_db),
):
    """Admin route: returns unread notification count for admins."""
    result = await db.execute(
        select(func.count(models.Notification.id))
        .where(models.Notification.user_id.is_(None))
        .where(models.Notification.recipient_role == models.RoleEnum.admin)
        .where(models.Notification.is_read == False)
    )
    count = result.scalar_one() or 0
    return schemas.NotificationUnreadCount(unread_count=count)

@app.get("/admin/notifications/", response_model=List[schemas.NotificationRead])
async def list_admin_notifications(
    limit: int = Query(20, ge=1, le=100),
    current_user: models.User = Depends(security.require_admin),
    db: AsyncSession = Depends(database.get_db),
):
    """Admin route: returns recent admin notifications, newest first."""
    query = (
        select(models.Notification)
        .where(models.Notification.user_id.is_(None))
        .where(models.Notification.recipient_role == models.RoleEnum.admin)
        .order_by(models.Notification.created_at.desc())
        .limit(limit)
    )
    result = await db.execute(query)
    return result.scalars().all()

@app.patch("/notifications/{notification_id}/read", response_model=schemas.NotificationRead)
async def mark_notification_as_read(
    notification_id: int,
    current_user: models.User = Depends(security.get_current_user),
    db: AsyncSession = Depends(database.get_db),
):
    """
    Mark a single notification as read.
    - Personal notification (user_id is not None):
      Must match current_user.id. If different: 403 Forbidden.
    - Admin pool notification (user_id is None and recipient_role == admin):
      Must have current_user.role == admin. If non-admin: 403 Forbidden.
    - Not found: 404 Not Found.
    """
    result = await db.execute(
        select(models.Notification).where(models.Notification.id == notification_id)
    )
    notification = result.scalar_one_or_none()
    if not notification:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Notification not found")

    if notification.user_id is not None:
        if notification.user_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Not authorized to access this notification",
            )
    elif notification.recipient_role == models.RoleEnum.admin:
        if current_user.role != models.RoleEnum.admin:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Admin access required to mark admin notifications as read",
            )
    else:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to access this notification",
        )

    notification.is_read = True
    await db.commit()
    await db.refresh(notification)
    return notification

@app.post("/admin/notifications/mark-all-read")
async def mark_all_admin_notifications_as_read(
    current_user: models.User = Depends(security.require_admin),
    db: AsyncSession = Depends(database.get_db),
):
    """Admin route: marks all unread admin notifications as read."""
    stmt = (
        update(models.Notification)
        .where(
            models.Notification.user_id.is_(None),
            models.Notification.recipient_role == models.RoleEnum.admin,
            models.Notification.is_read == False,
        )
        .values(is_read=True)
    )
    await db.execute(stmt)
    await db.commit()
    return {"message": "All admin notifications marked as read"}
