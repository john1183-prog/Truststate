from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator
from typing import List, Optional
from datetime import datetime
from models import RoleEnum, PropertyTypeEnum, PropertyStatusEnum, InspectionStatusEnum, LegalRequestStatusEnum

# --- User Schemas ---
class UserBase(BaseModel):
    name: str
    email: EmailStr
    phone: str
    role: RoleEnum
    specializations: Optional[List[str]] = None
    bio: Optional[str] = None
    years_of_experience: Optional[int] = None
    bar_enrollment_number: Optional[str] = Field(default=None, min_length=3, max_length=80)

    @field_validator("specializations", mode="before")
    @classmethod
    def parse_specializations(cls, v):
        if isinstance(v, str):
            return [s.strip() for s in v.split(",") if s.strip()]
        return v

class UserCreate(UserBase):
    pass

class UserRegister(UserBase):
    password: str = Field(min_length=8, max_length=128)

    @model_validator(mode="after")
    def require_lawyer_enrollment_number(self):
        if self.bar_enrollment_number is not None:
            self.bar_enrollment_number = self.bar_enrollment_number.strip().upper() or None
        if self.role == RoleEnum.lawyer and not self.bar_enrollment_number:
            raise ValueError("A Nigerian Bar enrollment number is required for lawyer registration")
        return self

class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)

class UserUpdate(BaseModel):
    is_verified: Optional[bool] = None
    is_active: Optional[bool] = None
    specializations: Optional[List[str]] = None
    bio: Optional[str] = None
    years_of_experience: Optional[int] = None
    bar_enrollment_number: Optional[str] = Field(default=None, min_length=3, max_length=80)

class UserRead(UserBase):
    id: int
    is_verified: bool
    is_active: bool = True
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)

# Public-facing user projections deliberately exclude account email and internal state.
class AgentPublicRead(BaseModel):
    id: int
    name: str
    phone: str
    is_verified: bool

    model_config = ConfigDict(from_attributes=True)


class LawyerPublicRead(BaseModel):
    id: int
    name: str
    phone: str
    specializations: Optional[List[str]] = None
    bio: Optional[str] = None
    years_of_experience: Optional[int] = None
    bar_enrollment_number: Optional[str] = None
    is_verified: bool

    @field_validator("specializations", mode="before")
    @classmethod
    def parse_specializations(cls, v):
        if isinstance(v, str):
            return [s.strip() for s in v.split(",") if s.strip()]
        return v

    model_config = ConfigDict(from_attributes=True)

class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserRead

class ChangePasswordRequest(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=8, max_length=128)


class PasswordResetRequest(BaseModel):
    email: EmailStr


class PasswordResetConfirmRequest(BaseModel):
    token: str = Field(min_length=32, max_length=256)
    new_password: str = Field(min_length=8, max_length=128)

# --- Property Image Schemas ---
class PropertyImageBase(BaseModel):
    cloudinary_url: str
    is_main: bool = False

class PropertyImageCreate(PropertyImageBase):
    pass

class PropertyImageRead(PropertyImageBase):
    id: int
    property_id: int

    model_config = ConfigDict(from_attributes=True)

# --- Property Schemas ---
class PropertyBase(BaseModel):
    title: str
    description: str
    price: int = Field(gt=0, description="Price in Naira")
    property_type: PropertyTypeEnum
    bedrooms: int = Field(ge=0)
    bathrooms: int = Field(ge=0)
    neighborhood: str
    address: str

class PropertyCreate(PropertyBase):
    pass

class PropertyContentUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    price: Optional[int] = None
    property_type: Optional[PropertyTypeEnum] = None
    bedrooms: Optional[int] = None
    bathrooms: Optional[int] = None
    neighborhood: Optional[str] = None
    address: Optional[str] = None

class PropertyAgentUpdate(PropertyContentUpdate):
    pass

class PropertyUpdate(PropertyContentUpdate):
    status: Optional[PropertyStatusEnum] = None
    is_verified: Optional[bool] = None

class PropertyAdminUpdate(PropertyUpdate):
    pass

class PropertyRead(PropertyBase):
    id: int
    agent_id: int
    is_verified: bool
    status: PropertyStatusEnum
    views: int = 0
    created_at: datetime
    agent: AgentPublicRead
    images: List[PropertyImageRead] = []

    model_config = ConfigDict(from_attributes=True)

# Lightweight summary used inside InspectionRequestRead — avoids re-fetching
# the whole property (with its images/agent) just to show which listing an
# enquiry is about.
class PropertySummary(BaseModel):
    id: int
    title: str
    neighborhood: str

    model_config = ConfigDict(from_attributes=True)

# --- Inspection Request Schemas ("Schedule a View" / Enquiries) ---
class InspectionRequestBase(BaseModel):
    name: str
    phone: str
    email: Optional[str] = None
    preferred_date: str
    message: Optional[str] = None

class InspectionRequestCreate(InspectionRequestBase):
    pass

class InspectionRequestUpdate(BaseModel):
    status: InspectionStatusEnum

class InspectionRequestRead(InspectionRequestBase):
    id: int
    property_id: int
    status: InspectionStatusEnum
    created_at: datetime
    property: PropertySummary

    model_config = ConfigDict(from_attributes=True)

# --- Legal Services Schemas ---
class LawyerSummary(BaseModel):
    id: int
    name: str
    email: EmailStr
    phone: str
    specializations: Optional[List[str]] = None
    bio: Optional[str] = None
    years_of_experience: Optional[int] = None
    bar_enrollment_number: Optional[str] = None
    is_verified: bool

    @field_validator("specializations", mode="before")
    @classmethod
    def parse_specializations(cls, v):
        if isinstance(v, str):
            return [s.strip() for s in v.split(",") if s.strip()]
        return v

    model_config = ConfigDict(from_attributes=True)

class LegalRequestBase(BaseModel):
    name: str
    phone: str
    email: Optional[EmailStr] = None
    service_type: str
    message: Optional[str] = None
    lawyer_id: Optional[int] = None

class LegalRequestCreate(LegalRequestBase):
    pass

class LegalRequestUpdate(BaseModel):
    status: Optional[LegalRequestStatusEnum] = None
    lawyer_id: Optional[int] = None


class LegalRequestLawyerUpdate(BaseModel):
    status: LegalRequestStatusEnum

class LegalRequestRead(LegalRequestBase):
    id: int
    status: LegalRequestStatusEnum
    created_at: datetime
    lawyer: Optional[LawyerSummary] = None

    model_config = ConfigDict(from_attributes=True)

# --- Notification Schemas ---
class NotificationRead(BaseModel):
    id: int
    notification_type: str
    title: str
    message: str
    link: Optional[str] = None
    is_read: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)

class NotificationUnreadCount(BaseModel):
    unread_count: int
