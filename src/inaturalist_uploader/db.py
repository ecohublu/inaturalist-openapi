from collections.abc import Iterator
from contextlib import contextmanager

from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import Session, sessionmaker

from .models import Base


def create_db_engine(database_url: str):
    connect_args = {}
    if database_url.startswith("sqlite"):
        connect_args["check_same_thread"] = False
    return create_engine(database_url, future=True, pool_pre_ping=True, connect_args=connect_args)


def create_session_factory(database_url: str) -> sessionmaker[Session]:
    engine = create_db_engine(database_url)
    ensure_schema_compatibility(engine)
    return sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)


def init_db(database_url: str) -> None:
    engine = create_db_engine(database_url)
    Base.metadata.create_all(bind=engine)
    ensure_schema_compatibility(engine)


def ensure_schema_compatibility(engine) -> None:
    inspector = inspect(engine)
    tables = set(inspector.get_table_names())
    if "upload_batches" not in tables:
        return

    existing_columns = {column["name"] for column in inspector.get_columns("upload_batches")}
    batch_column_defs = {
        "project_name": "VARCHAR(255)",
        "site_name": "VARCHAR(255)",
        "survey_date": "VARCHAR(8)",
        "image_count": "INTEGER NOT NULL DEFAULT 0",
        "video_count": "INTEGER NOT NULL DEFAULT 0",
        "unsupported_count": "INTEGER NOT NULL DEFAULT 0",
        "status": "VARCHAR(50) NOT NULL DEFAULT 'pending'",
        "started_at": "TIMESTAMP NULL",
        "finished_at": "TIMESTAMP NULL",
    }

    with engine.begin() as connection:
        for column_name, column_ddl in batch_column_defs.items():
            if column_name not in existing_columns:
                connection.execute(
                    text(f"ALTER TABLE upload_batches ADD COLUMN {column_name} {column_ddl}")
                )


@contextmanager
def session_scope(factory: sessionmaker[Session]) -> Iterator[Session]:
    session = factory()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
