from datetime import date, timedelta
import re
from typing import Dict, List, Literal, Optional
from pydantic import BaseModel, Field, field_validator

BLOOD_GROUPS = ("A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-")
BloodGroup = Literal["A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-"]
RoleType = Literal["super_admin", "district_admin", "mandalam_coord", "panchayat_coord", "city_coord"]
ManageableRoleType = Literal["district_admin", "mandalam_coord", "panchayat_coord", "city_coord"]
GenderType = Literal["Male", "Female", "Other"]
UnitType = Literal["Panchayat", "Municipality", "Corporation"]

# Which donor blood groups can donate red blood cells to a recipient blood group
COMPATIBLE_DONORS: Dict[str, List[str]] = {
    "O-": ["O-"],
    "O+": ["O+", "O-"],
    "A-": ["A-", "O-"],
    "A+": ["A+", "A-", "O+", "O-"],
    "B-": ["B-", "O-"],
    "B+": ["B+", "B-", "O+", "O-"],
    "AB-": ["AB-", "A-", "B-", "O-"],
    "AB+": ["AB+", "AB-", "A+", "A-", "B+", "B-", "O+", "O-"],
}


def normalize_phone(raw_phone: str) -> str:
    digits = re.sub(r"\D", "", raw_phone or "")
    if len(digits) == 12 and digits.startswith("91"):
        return digits[2:]
    if len(digits) == 11 and digits.startswith("0"):
        return digits[1:]
    return digits


def normalize_full_name(raw_name: str) -> str:
    collapsed = " ".join((raw_name or "").split())
    return re.sub(
        r"[A-Za-zÀ-ÖØ-öø-ÿ]+",
        lambda m: m.group(0)[0].upper() + m.group(0)[1:].lower(),
        collapsed,
    )


def compute_age(date_of_birth: str) -> int:
    dob = date.fromisoformat(date_of_birth)
    today = date.today()
    return today.year - dob.year - ((today.month, today.day) < (dob.month, dob.day))


def validate_dob(value: str) -> str:
    parsed = date.fromisoformat(value)
    age = compute_age(parsed.isoformat())
    if age < 0 or age > 100:
        raise ValueError("Donor age calculated from Date of Birth must be between 0 and 100")
    return parsed.isoformat()


def compute_eligibility(last_donated_date: Optional[str], is_available: bool, cooldown_days: int = 90) -> dict:
    if not last_donated_date:
        return {
            "is_eligible": True,
            "days_since_donation": None,
            "days_until_eligible": 0,
            "next_eligible_date": None,
            "can_donate_now": bool(is_available),
        }

    donated_dt = date.fromisoformat(last_donated_date)
    today = date.today()
    days_since = (today - donated_dt).days
    days_remaining = max(0, cooldown_days - days_since)
    is_eligible = days_since >= cooldown_days
    next_eligible = (donated_dt + timedelta(days=cooldown_days)).isoformat() if not is_eligible else None
    return {
        "is_eligible": is_eligible,
        "days_since_donation": days_since,
        "days_until_eligible": days_remaining,
        "next_eligible_date": next_eligible,
        "can_donate_now": bool(is_available) and is_eligible,
    }


class LoginRequest(BaseModel):
    username: str = Field(min_length=2, max_length=64)
    password: str = Field(min_length=4, max_length=128)


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(min_length=4, max_length=128)
    new_password: str = Field(min_length=6, max_length=128)


class UserScopeInfo(BaseModel):
    district_id: Optional[int] = None
    district_name: Optional[str] = None
    mandalam_id: Optional[int] = None
    mandalam_name: Optional[str] = None
    panchayat_id: Optional[int] = None
    panchayat_name: Optional[str] = None
    city_id: Optional[int] = None
    city_name: Optional[str] = None


class UserOut(BaseModel):
    id: int
    username: str
    full_name: str
    phone: str
    role: RoleType
    is_active: bool
    scope: UserScopeInfo
    created_at: str


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class DonorBase(BaseModel):
    full_name: str = Field(min_length=2, max_length=100)
    blood_group: BloodGroup
    phone: str = Field(min_length=7, max_length=20)
    whatsapp: Optional[str] = Field(default=None, max_length=20)
    date_of_birth: str
    gender: GenderType = "Male"
    house_name: str = Field(default="", max_length=150)
    city_id: int
    address_note: str = Field(default="", max_length=200)
    last_donated_date: Optional[str] = None
    is_available: bool = True
    notes: str = Field(default="", max_length=300)

    @field_validator("full_name")
    @classmethod
    def format_full_name(cls, v: str) -> str:
        formatted = normalize_full_name(v)
        if len(formatted) < 2:
            raise ValueError("Full name must be at least 2 characters")
        return formatted

    @field_validator("phone")
    @classmethod
    def validate_phone_digits(cls, v: str) -> str:
        if len(normalize_phone(v)) < 7:
            raise ValueError("Phone number must contain at least 7 digits")
        return v.strip()

    @field_validator("date_of_birth")
    @classmethod
    def check_dob(cls, v: str) -> str:
        return validate_dob(v)

    @field_validator("last_donated_date")
    @classmethod
    def validate_date(cls, v: Optional[str]) -> Optional[str]:
        if v is None or v == "":
            return None
        parsed = date.fromisoformat(v)
        if parsed > date.today():
            raise ValueError("Last donated date cannot be in the future")
        return parsed.isoformat()


class DonorCreate(DonorBase):
    pass


class DonorUpdate(BaseModel):
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=100)
    blood_group: Optional[BloodGroup] = None
    phone: Optional[str] = Field(default=None, min_length=7, max_length=20)
    whatsapp: Optional[str] = Field(default=None, max_length=20)
    date_of_birth: Optional[str] = None
    gender: Optional[GenderType] = None
    house_name: Optional[str] = Field(default=None, max_length=150)
    city_id: Optional[int] = None
    address_note: Optional[str] = Field(default=None, max_length=200)
    last_donated_date: Optional[str] = None
    is_available: Optional[bool] = None
    notes: Optional[str] = Field(default=None, max_length=300)

    @field_validator("full_name")
    @classmethod
    def format_full_name(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        formatted = normalize_full_name(v)
        if len(formatted) < 2:
            raise ValueError("Full name must be at least 2 characters")
        return formatted

    @field_validator("phone")
    @classmethod
    def validate_phone_digits(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        if len(normalize_phone(v)) < 7:
            raise ValueError("Phone number must contain at least 7 digits")
        return v.strip()

    @field_validator("date_of_birth")
    @classmethod
    def check_dob(cls, v: Optional[str]) -> Optional[str]:
        if v is None or v == "":
            return None
        return validate_dob(v)

    @field_validator("last_donated_date")
    @classmethod
    def validate_date(cls, v: Optional[str]) -> Optional[str]:
        if v is None or v == "":
            return None
        parsed = date.fromisoformat(v)
        if parsed > date.today():
            raise ValueError("Last donated date cannot be in the future")
        return parsed.isoformat()


class AvailabilityPatch(BaseModel):
    is_available: bool


class MarkDonatedRequest(BaseModel):
    donated_date: Optional[str] = None

    @field_validator("donated_date")
    @classmethod
    def validate_date(cls, v: Optional[str]) -> Optional[str]:
        if v is None or v == "":
            return None
        parsed = date.fromisoformat(v)
        if parsed > date.today():
            raise ValueError("Donation date cannot be in the future")
        return parsed.isoformat()


class DonorOut(BaseModel):
    id: int
    full_name: str
    blood_group: BloodGroup
    phone: str
    whatsapp: Optional[str]
    date_of_birth: str
    age: int
    gender: GenderType
    house_name: str
    city_id: int
    city_name: str
    panchayat_id: int
    panchayat_name: str
    mandalam_id: int
    mandalam_name: str
    district_id: int
    district_name: str
    address_note: str
    last_donated_date: Optional[str]
    is_available: bool
    is_eligible: bool
    can_donate_now: bool
    days_since_donation: Optional[int]
    days_until_eligible: int
    next_eligible_date: Optional[str]
    notes: str
    created_at: str
    updated_at: str


class DonorPageOut(BaseModel):
    items: List[DonorOut]
    total: int
    page: int
    page_size: int
    total_pages: int


class CreateDistrictRequest(BaseModel):
    name: str = Field(min_length=2, max_length=100)


class CreateMandalamRequest(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    district_id: Optional[int] = None


class CreatePanchayatRequest(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    unit_type: UnitType = "Panchayat"
    mandalam_id: int


class CreateCityRequest(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    panchayat_id: int


class CreateCoordinatorRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=100)
    username: str = Field(min_length=3, max_length=50, pattern=r"^[a-zA-Z0-9_.-]+$")
    phone: str = Field(min_length=7, max_length=20)
    password: str = Field(min_length=6, max_length=128)
    role: ManageableRoleType
    district_id: Optional[int] = None
    mandalam_id: Optional[int] = None
    panchayat_id: Optional[int] = None
    city_id: Optional[int] = None

    @field_validator("full_name")
    @classmethod
    def format_full_name(cls, v: str) -> str:
        formatted = normalize_full_name(v)
        if len(formatted) < 2:
            raise ValueError("Full name must be at least 2 characters")
        return formatted


class UpdateUserRequest(BaseModel):
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=100)
    username: Optional[str] = Field(default=None, min_length=3, max_length=50, pattern=r"^[a-zA-Z0-9_.-]+$")
    phone: Optional[str] = Field(default=None, min_length=7, max_length=20)
    password: Optional[str] = Field(default=None, min_length=6, max_length=128)
    role: Optional[ManageableRoleType] = None
    district_id: Optional[int] = None
    mandalam_id: Optional[int] = None
    panchayat_id: Optional[int] = None
    city_id: Optional[int] = None
    is_active: Optional[bool] = None

    @field_validator("full_name")
    @classmethod
    def format_full_name(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        formatted = normalize_full_name(v)
        if len(formatted) < 2:
            raise ValueError("Full name must be at least 2 characters")
        return formatted


class CoordinatorStatusPatch(BaseModel):
    is_active: bool
