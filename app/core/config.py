from functools import lru_cache

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_env: str = "development"
    app_name: str = "FlyRank Widget Platform"
    api_base_url: str = "http://localhost:8000"
    allowed_origins: str = "http://localhost:5500"
    database_url: str = "postgresql://flyrank:flyrank_dev_password@localhost:5432/flyrank"
    auth_mode: str = "local"
    supabase_jwks_url: str = ""
    supabase_jwt_audience: str = "authenticated"
    rate_limit_max: int = 5
    rate_limit_window_seconds: int = 60
    max_submission_bytes: int = 8192
    widget_config_cache_seconds: int = 60
    widget_js_cache_seconds: int = 31536000
    notification_retries: int = 2

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    @model_validator(mode="after")
    def _refuse_unsafe_auth(self) -> "Settings":
        """Fail at startup instead of silently running with spoofable auth.

        AUTH_MODE=local trusts `Bearer tenant:<id>` from any caller, so it is only allowed
        when APP_ENV is development or test. No other auth mode is implemented yet.
        """
        if self.auth_mode != "local":
            raise ValueError(f"AUTH_MODE={self.auth_mode!r} is not implemented; only 'local' exists")
        if self.app_env not in {"development", "test"}:
            raise ValueError("AUTH_MODE=local accepts unauthenticated tenant IDs and is only allowed with APP_ENV=development or test")
        if self.rate_limit_max < 1 or self.rate_limit_window_seconds < 1 or self.max_submission_bytes < 1:
            raise ValueError("rate limit and body size settings must be positive")
        return self

    @property
    def allowed_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.allowed_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()

