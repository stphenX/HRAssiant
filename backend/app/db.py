from collections.abc import Iterator
from functools import lru_cache
from pathlib import Path

from fastapi import Depends
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker

from app.config import Settings, get_settings
from app.models import Base


@lru_cache
def get_engine_for_path(database_path: str):
    path = Path(database_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    engine = create_engine(f"sqlite:///{path.as_posix()}", connect_args={'check_same_thread': False})

    @event.listens_for(engine, 'connect')
    def enable_foreign_keys(dbapi_connection, _):
        cursor = dbapi_connection.cursor()
        cursor.execute('PRAGMA foreign_keys=ON')
        cursor.close()

    Base.metadata.create_all(engine)
    return engine


def get_db(settings: Settings = Depends(get_settings)) -> Iterator[Session]:
    engine = get_engine_for_path(str(settings.data_dir / 'resume.db'))
    SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)
    with SessionLocal() as session:
        yield session


def create_schema(settings: Settings | None = None) -> None:
    settings = settings or get_settings()
    get_engine_for_path(str(settings.data_dir / 'resume.db'))
