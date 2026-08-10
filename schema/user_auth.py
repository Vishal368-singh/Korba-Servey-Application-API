from datetime import datetime

from pydantic import BaseModel


class UserCreate(BaseModel):
    username: str
    password: str
    surveyor_name: str
    surveyor_name_hindi: str
    role: str
    email: str
    mobile: str
    zone: str
    zone_hindi: str
    ward: str
    ward_hindi: str
    target: int = 0
    


class UserSync(BaseModel):
    id: int | None = None
    username: str
    password: str | None = None
    ward: str | None = None
    zone: str | None = None
    role: str | None = None
    ward_hindi: str | None = None
    zone_hindi: str | None = None
    surveyor_name: str | None = None
    surveyor_name_hindi: str | None = None
    surveyor_id: str | None = None
    mobile: str | None = None
    email: str | None = None
    access_token: str | None = None
    token_type: str | None = None
    refresh_token: str | None = None
    token_expiry: datetime | None = None
    is_logged_in: bool | int | None = None
    last_login: datetime | None = None
    target:str | None = None
    completed:str | None = None


class UserLogout(BaseModel):
    username: str | None = None


class RefreshTokenRequest(BaseModel):
    refresh_token: str

class SurveyorResponse(BaseModel):
    username: str
    status: str
    role: str
    surveyor_name: str | None = None
    surveyor_id: str | None = None
    target: str | None = None