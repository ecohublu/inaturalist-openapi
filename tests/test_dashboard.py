from pathlib import Path

from fastapi.testclient import TestClient

from inaturalist_uploader import dashboard
from inaturalist_uploader.models import UploadBatch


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
