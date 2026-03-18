from pathlib import Path

from fastapi.testclient import TestClient

from inaturalist_uploader import dashboard
from inaturalist_uploader.enums import UploadStatus
from inaturalist_uploader.models import UploadBatch, UploadItem


def test_dashboard_root_renders_snapshot(monkeypatch, session, tmp_path: Path) -> None:
    batch = UploadBatch(
        name="project-a-site-1-20260318",
        source_dir=str(tmp_path / "project-a" / "site-1" / "20260318"),
        project_name="project-a",
        site_name="site-1",
        survey_date="20260318",
        image_count=1,
        video_count=1,
        unsupported_count=0,
        status="pending",
    )
    session.add(batch)
    session.commit()

    class DummySettings:
        database_url = "sqlite:///unused.db"

    monkeypatch.setattr(dashboard, "load_settings", lambda: DummySettings())
    monkeypatch.setattr(dashboard, "create_session_factory", lambda _: lambda: session)

    client = TestClient(dashboard.app)
    response = client.get("/")

    assert response.status_code == 200
    assert "iNaturalist Uploader Dashboard" in response.text
    assert "project-a" in response.text
    assert "site-1" in response.text
    assert "20260318" in response.text


def test_dashboard_api_returns_snapshot(monkeypatch, session, tmp_path: Path) -> None:
    batch = UploadBatch(
        name="project-a-site-1-20260318",
        source_dir=str(tmp_path / "project-a" / "site-1" / "20260318"),
        project_name="project-a",
        site_name="site-1",
        survey_date="20260318",
        image_count=2,
        video_count=1,
        unsupported_count=0,
        status="pending",
    )
    session.add(batch)
    session.flush()
    session.add(
        UploadItem(
            batch_id=batch.id,
            file_path="a.jpg",
            file_hash="hash-a",
            status=UploadStatus.PENDING,
        )
    )
    session.commit()

    class DummySettings:
        database_url = "sqlite:///unused.db"

    monkeypatch.setattr(dashboard, "load_settings", lambda: DummySettings())
    monkeypatch.setattr(dashboard, "create_session_factory", lambda _: lambda: session)

    client = TestClient(dashboard.app)
    response = client.get("/api/dashboard")

    assert response.status_code == 200
    payload = response.json()
    assert payload["total_batches"] == 1
    assert payload["total_items"] == 1
    assert payload["batches"][0]["project_name"] == "project-a"
    assert payload["batches"][0]["display_status"] == "待上傳"


def test_batches_api_supports_status_filter(monkeypatch, session, tmp_path: Path) -> None:
    pending_batch = UploadBatch(
        name="project-a-site-1-20260318",
        source_dir=str(tmp_path / "project-a" / "site-1" / "20260318"),
        project_name="project-a",
        site_name="site-1",
        survey_date="20260318",
        status="pending",
    )
    completed_batch = UploadBatch(
        name="project-b-site-2-20260319",
        source_dir=str(tmp_path / "project-b" / "site-2" / "20260319"),
        project_name="project-b",
        site_name="site-2",
        survey_date="20260319",
        status="completed",
    )
    session.add_all([pending_batch, completed_batch])
    session.flush()
    session.add_all(
        [
            UploadItem(
                batch_id=pending_batch.id,
                file_path="pending.jpg",
                file_hash="hash-p",
                status=UploadStatus.PENDING,
            ),
            UploadItem(
                batch_id=completed_batch.id,
                file_path="done.jpg",
                file_hash="hash-c",
                status=UploadStatus.COMPLETED,
            ),
        ]
    )
    session.commit()

    class DummySettings:
        database_url = "sqlite:///unused.db"

    monkeypatch.setattr(dashboard, "load_settings", lambda: DummySettings())
    monkeypatch.setattr(dashboard, "create_session_factory", lambda _: lambda: session)

    client = TestClient(dashboard.app)
    response = client.get("/api/batches", params={"status": "已完成"})

    assert response.status_code == 200
    payload = response.json()
    assert len(payload) == 1
    assert payload[0]["project_name"] == "project-b"
    assert payload[0]["display_status"] == "已完成"


def test_batch_detail_api_returns_one_batch(monkeypatch, session, tmp_path: Path) -> None:
    batch = UploadBatch(
        name="project-a-site-1-20260318",
        source_dir=str(tmp_path / "project-a" / "site-1" / "20260318"),
        project_id=281532,
        project_name="project-a",
        site_name="site-1",
        survey_date="20260318",
        image_count=3,
        video_count=1,
        unsupported_count=1,
        status="failed",
    )
    session.add(batch)
    session.flush()
    session.add_all(
        [
            UploadItem(
                batch_id=batch.id,
                file_path="done.jpg",
                file_hash="hash-d",
                status=UploadStatus.COMPLETED,
            ),
            UploadItem(
                batch_id=batch.id,
                file_path="failed.jpg",
                file_hash="hash-f",
                status=UploadStatus.FAILED,
                error_message="boom",
            ),
        ]
    )
    session.commit()

    class DummySettings:
        database_url = "sqlite:///unused.db"

    monkeypatch.setattr(dashboard, "load_settings", lambda: DummySettings())
    monkeypatch.setattr(dashboard, "create_session_factory", lambda _: lambda: session)

    client = TestClient(dashboard.app)
    response = client.get(f"/api/batches/{batch.id}")

    assert response.status_code == 200
    payload = response.json()
    assert payload["project_id"] == 281532
    assert payload["failed_items"] == 1
    assert payload["total_items"] == 2
