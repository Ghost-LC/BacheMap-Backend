"""Configuracion central de la API (leer de .env)."""
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    app_name: str = "API Reporte de baches y danos viales"
    app_version: str = "0.1.0"
    database_url: str = "postgresql+psycopg://postgres:master@localhost:5432/baches_db"
    jwt_secret: str = "secreto-temporal"
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 1440
    storage_dir: str = "storage"
    debug: bool = True


@lru_cache
def get_settings() -> Settings:
    return Settings()
