from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # Server
    app_name: str
    app_env: str
    app_debug: bool
    app_host: str
    app_port: int

    # Database
    postgres_user: str
    postgres_password: str
    postgres_db: str
    postgres_host: str
    postgres_port: int
    database_url: str

    # JWT
    jwt_secret_key: str
    jwt_algorithm: str
    jwt_access_token_expire_minutes: int
    jwt_refresh_token_expire_days: int
    jwt_password_reset_token_expire_minutes: int = 30

    # CORS
    cors_origins: str

    # Logging
    log_level: str

    # Rate limiting
    rate_limit_enabled: bool = True
    rate_limit_requests: int = 120
    rate_limit_window_seconds: int = 60

    # Reminders worker
    reminders_worker_enabled: bool = False
    reminders_worker_interval_seconds: int = 60

    # Email
    frontend_url: str = "http://localhost:3000"
    smtp_host: str | None = None
    smtp_port: int = 587
    smtp_user: str | None = None
    smtp_password: str | None = None
    smtp_from: str = "no-reply@task-planner.local"
    smtp_use_tls: bool = True

    @field_validator("database_url")
    @classmethod
    def select_postgres_driver(cls, url: str) -> str:
        # Managed Postgres URLs omit the SQLAlchemy driver.
        scheme, separator, address = url.partition("://")
        if separator and scheme in {"postgres", "postgresql"}:
            return f"postgresql+psycopg2://{address}"
        return url

    @model_validator(mode="after")
    def validate_production(self):
        if self.app_env == "production":
            if self.app_debug or not self.rate_limit_enabled:
                raise ValueError("Production requires debug off and rate limiting on")
            if len(self.jwt_secret_key) < 32 or self.jwt_secret_key.startswith(
                "your-secret"
            ):
                raise ValueError("Provide a random production JWT key")
            if self.postgres_password == "task_planner" or not self.postgres_password:
                raise ValueError("Replace the example database password")
            if "*" in self.cors_origins:
                raise ValueError("Specify explicit CORS origins")
        return self

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()
