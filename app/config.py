from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Configuración de la app, leída desde variables de entorno o .env."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_name: str = "SLA Tracker API"
    database_url: str = "sqlite:///./sla_tracker.db"
    jwt_secret: str = "dev-only-secret-change-me-in-production-please"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60


settings = Settings()
