from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg2://cms:cms@localhost:5432/cms"
    use_mocks: bool = True
    builder_url: str = "http://localhost:8001"
    metrics_url: str = "http://localhost:8002/graphql"
    http_timeout_seconds: float = 60.0
    # Clave compartida con el Builder (cabecera X-API-Key). Vacía = el Builder no la exige (solo local).
    builder_api_key: str = ""
    # Orígenes permitidos por CORS, separados por coma. Ej: https://mi-cms.vercel.app
    cors_origins: str = "*"
    # API de métricas: clave (X-API-Key) y dirección PÚBLICA de la que los blogs cargan beacon.js.
    metrics_api_key: str = ""
    metrics_public_url: str = ""  # ej. https://metricas.midominio.com ; vacío = los blogs no mandan visitas

    scheduler_enabled: bool = True
    scheduler_interval_seconds: int = 30
    # Acceso al panel: contraseña única, sin usuarios. Vacía = sin protección (solo para desarrollo local).
    admin_password: str = ""
    # Clave para firmar las sesiones. Si se deja vacía se deriva de la contraseña (cambiarla cierra las sesiones).
    auth_secret: str = ""
    auth_session_hours: int = 12

    github_token: str = ""
    

    @property
    def cors_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()] or ["*"]


@lru_cache
def get_settings() -> Settings:
    return Settings()
