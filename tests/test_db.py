from pathlib import Path

from sqlalchemy import text

from inaturalist_uploader.db import create_db_engine, init_db


def test_init_db_creates_tables(tmp_path: Path) -> None:
    db_path = tmp_path / "db.sqlite3"
    database_url = f"sqlite:///{db_path}"

    init_db(database_url)
    engine = create_db_engine(database_url)

    with engine.connect() as connection:
        tables = {
            row[0]
            for row in connection.execute(
                text("SELECT name FROM sqlite_master WHERE type='table'")
            ).fetchall()
        }

    assert {"upload_batches", "upload_items", "inaturalist_records"} <= tables
