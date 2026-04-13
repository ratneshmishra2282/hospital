from pydantic import BaseModel, EmailStr, Field


class UserCreateRequest(BaseModel):
    email: EmailStr
    full_name: str
    password: str
    role_name: str
    facility_id: str | None = None
    department_id: str | None = None


class RoleCreateRequest(BaseModel):
    name: str
    description: str | None = None
    permission_keys: list[str] = Field(default_factory=list)
