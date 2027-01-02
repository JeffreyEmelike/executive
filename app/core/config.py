from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict

from pydantic import Field, model_validator


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    environment: str = "development"
    log_level: str = "INFO"
    database_url: str
    redis_url: str = "redis://127.0.0.1:6379/0"
    frontend_origin: str = "http://localhost:5173"
    jwt_secret: str = Field(min_length=32)
    access_token_minutes: int = 15
    refresh_token_days: int = 30
    reset_token_minutes: int = 30
    cookie_secure: bool = True
    email_backend: str = "console"
    resend_api_key: str = ""
    email_from: str = ""
    model_provider: str = "openai"
    openai_api_key: str = ""
    openai_model: str = "gpt-6-luna"
    max_output_tokens: int = 2000

    @model_validator(mode="after")
    def check_production(self):
        if self.environment == "production":
            if self.email_backend != "resend" or not self.cookie_secure:
                raise ValueError("Production needs Resend and secure cookies")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()