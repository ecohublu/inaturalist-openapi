from pathlib import Path

import pytest
from sqlalchemy.orm import Session

from inaturalist_uploader.db import create_session_factory, init_db


@pytest.fixture()
def session(tmp_path: Path) -> Session:
    db_path = tmp_path / "test.sqlite3"
    database_url = f"sqlite:///{db_path}"
    init_db(database_url)
    factory = create_session_factory(database_url)
    session = factory()
    try:
        yield session
    finally:
        session.close()
