from pydantic import BaseModel, Field
from datetime import datetime
from typing import Optional


class User(BaseModel):
    username: str = "user1"
    password: str = "pass1"


class Token(BaseModel):
    id: int
    username: str
    ward: str | None = None
    zone: str | None = None
    user_id: str | None = None
    surveyor_name: str | None = None
    surveyor_id: str | None = None
    role: str | None = None
    mobile: str | None = None
    email: str | None = None
    access_token: str
    token_type: str
    refresh_token: str | None = None
    token_expiry: datetime | None = None
    is_logged_in: bool = False
    last_login: datetime | None = None
    completed: str | None = None
    target: str | None = None
    zone_hindi: str | None = None
    ward_hindi: str | None = None
    surveyor_name_hindi: str | None = None
    


class TokenData(BaseModel):
    username: Optional[str] = None
