from datetime import time
from zoneinfo import ZoneInfo

from pydantic import BaseModel, EmailStr, Field, field_validator, model_validator


class RegisterIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=10, max_length=128)
    full_name: str = Field(min_length=1, max_length=150)


class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(max_length=128)


class ForgotIn(BaseModel):
    email: EmailStr


class ResetIn(BaseModel):
    token: str = Field(max_length=200)
    password: str = Field(min_length=10, max_length=128)


class UserUpdate(BaseModel):
    full_name: str = Field(min_length=1, max_length=150)


class SettingsUpdate(BaseModel):
    timezone: str | None = None
    notification_prefs: dict | None = None
    proactive_enabled: bool | None = None
    briefing_time: time | None = None

    @field_validator("timezone")
    @classmethod
    def known_zone(cls, value):
        if value is not None:
            try:
                ZoneInfo(value)
            except Exception:
                raise ValueError("Unknown time zone")
        return value

    @model_validator(mode="after")
    def no_nulls(self):
        for name in self.model_fields_set - {"briefing_time"}:
            if getattr(self, name) is None:
                raise ValueError(f"{name} cannot be null")
        return self