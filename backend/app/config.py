from functools import lru_cache
from pathlib import Path

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=PROJECT_ROOT / '.env', extra='ignore')

    data_dir: Path = PROJECT_ROOT / 'data'
    model_base_url: str | None = None
    model_api_key: str | None = None
    model_name: str | None = None
    frontend_origin: str = 'http://localhost:5173'

    @field_validator('data_dir', mode='before')
    @classmethod
    def resolve_data_dir(cls, value):
        path = Path(value or PROJECT_ROOT / 'data')
        return path if path.is_absolute() else PROJECT_ROOT / path

    @property
    def model_configured(self) -> bool:
        return all(value and value.strip() for value in (self.model_base_url, self.model_api_key, self.model_name))


@lru_cache
def get_settings() -> Settings:
    return Settings()
