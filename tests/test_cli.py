from typer.testing import CliRunner

from inaturalist_uploader import cli


runner = CliRunner()


def test_init_db_command(monkeypatch) -> None:
    calls: list[str] = []

    class DummySettings:
        database_url = "sqlite:///cli.db"

    monkeypatch.setattr(cli, "load_settings", lambda: DummySettings())
    monkeypatch.setattr(cli, "init_db", lambda url: calls.append(url))

    result = runner.invoke(cli.app, ["init-db"])

    assert result.exit_code == 0
    assert calls == ["sqlite:///cli.db"]


def test_scan_command(monkeypatch, tmp_path) -> None:
    calls: dict[str, object] = {}

    class DummySession:
        def commit(self):
            calls["commit"] = True

        def close(self):
            calls["close"] = True

    class DummySummary:
        batch_id = 7
        created_count = 3
        skipped_duplicates = 1
        video_count = 2
        unsupported_count = 1
        skipped_existing_folder = False

    class DummyService:
        def __init__(self, session):
            calls["session"] = session

        def scan_directory(self, source_dir, *, batch_name, project_id):
            calls["source_dir"] = str(source_dir)
            calls["batch_name"] = batch_name
            calls["project_id"] = project_id
            return DummySummary()

    monkeypatch.setattr(cli, "open_session", lambda: DummySession())
    monkeypatch.setattr(cli, "UploadService", DummyService)

    photo_dir = tmp_path / "photos"
    photo_dir.mkdir()

    result = runner.invoke(
        cli.app,
        ["scan", str(photo_dir), "--batch-name", "batch-1", "--project-id", "12"],
    )

    assert result.exit_code == 0
    assert "Batch 7 created" in result.stdout
    assert calls["batch_name"] == "batch-1"
    assert calls["project_id"] == 12


def test_scan_command_skips_existing_folder(monkeypatch, tmp_path) -> None:
    class DummySession:
        def commit(self):
            pass

        def close(self):
            pass

    class DummySummary:
        batch_id = 7
        created_count = 0
        skipped_duplicates = 0
        video_count = 1
        unsupported_count = 0
        skipped_existing_folder = True

    class DummyService:
        def __init__(self, session):
            self.session = session

        def scan_directory(self, source_dir, *, batch_name, project_id):
            return DummySummary()

    monkeypatch.setattr(cli, "open_session", lambda: DummySession())
    monkeypatch.setattr(cli, "UploadService", DummyService)

    photo_dir = tmp_path / "photos"
    photo_dir.mkdir()

    result = runner.invoke(
        cli.app,
        ["scan", str(photo_dir), "--batch-name", "batch-1", "--project-id", "12"],
    )

    assert result.exit_code == 0
    assert "already exists" in result.stdout


def test_upload_batch_command(monkeypatch) -> None:
    calls: dict[str, object] = {}

    class DummySession:
        def commit(self):
            calls["commit"] = True

        def close(self):
            calls["close_session"] = True

    class DummyClient:
        def close(self):
            calls["close_client"] = True

    class DummyService:
        def __init__(self, session, client):
            calls["session"] = session
            calls["client"] = client

        def upload_pending_batch(self, batch_id, *, continue_on_error, limit):
            calls["batch_id"] = batch_id
            calls["continue_on_error"] = continue_on_error
            calls["limit"] = limit
            return [1, 2]

    monkeypatch.setattr(cli, "open_session", lambda: DummySession())
    monkeypatch.setattr(cli, "build_client", lambda: DummyClient())
    monkeypatch.setattr(cli, "UploadService", DummyService)

    result = runner.invoke(cli.app, ["upload-batch", "9", "--limit", "2", "--continue-on-error"])

    assert result.exit_code == 0
    assert "Completed 2 items in batch 9." in result.stdout
    assert calls["batch_id"] == 9
    assert calls["continue_on_error"] is True
    assert calls["limit"] == 2


def test_list_batches_command(monkeypatch) -> None:
    class DummySession:
        def commit(self):
            pass

        def rollback(self):
            pass

        def close(self):
            pass

    class DummyBatch:
        def __init__(self, batch_id: int):
            self.id = batch_id

    class DummyDetail:
        def __init__(self):
            self.id = 3
            self.name = "batch-3"
            self.project_name = "project-a"
            self.site_name = "site-1"
            self.survey_date = "20260318"
            self.status = "pending"
            self.total_items = 5
            self.completed_items = 1
            self.uploading_items = 2
            self.pending_items = 2
            self.failed_items = 0

    class DummyService:
        def __init__(self, session):
            self.session = session

        def list_batches(self):
            return [DummyBatch(3)]

        def get_batch_detail(self, batch_id):
            assert batch_id == 3
            return DummyDetail()

    monkeypatch.setattr(cli, "open_session", lambda: DummySession())
    monkeypatch.setattr(cli, "UploadService", DummyService)

    result = runner.invoke(cli.app, ["list-batches"])

    assert result.exit_code == 0
    assert "#3" in result.stdout
    assert "project-a" in result.stdout
    assert "items=5" in result.stdout


def test_show_batch_command(monkeypatch) -> None:
    class DummySession:
        def commit(self):
            pass

        def rollback(self):
            pass

        def close(self):
            pass

    class DummyDetail:
        id = 4
        name = "batch-4"
        project_name = "project-b"
        site_name = "site-2"
        survey_date = "20260319"
        project_id = 281532
        source_dir = "/app/photos/project-b/site-2/20260319"
        status = "completed"
        image_count = 12
        video_count = 1
        unsupported_count = 0
        total_items = 12
        completed_items = 12
        uploading_items = 0
        pending_items = 0
        failed_items = 0
        created_at = "2026-03-18T12:00:00Z"
        started_at = None
        finished_at = None

    class DummyService:
        def __init__(self, session):
            self.session = session

        def get_batch_detail(self, batch_id):
            assert batch_id == 4
            return DummyDetail()

    monkeypatch.setattr(cli, "open_session", lambda: DummySession())
    monkeypatch.setattr(cli, "UploadService", DummyService)

    result = runner.invoke(cli.app, ["show-batch", "4"])

    assert result.exit_code == 0
    assert "Batch ID: 4" in result.stdout
    assert "Project: project-b" in result.stdout
    assert "Image Count: 12" in result.stdout


def test_upload_open_batches_command(monkeypatch) -> None:
    calls: dict[str, object] = {}

    class DummySession:
        def commit(self):
            calls["commit"] = True

        def close(self):
            calls["close_session"] = True

    class DummyClient:
        def close(self):
            calls["close_client"] = True

    class DummySummary:
        processed_batches = 2
        completed_items = 5

    class DummyService:
        def __init__(self, session, client):
            calls["session"] = session
            calls["client"] = client

        def upload_open_batches(self, *, continue_on_error, limit_per_batch):
            calls["continue_on_error"] = continue_on_error
            calls["limit_per_batch"] = limit_per_batch
            return DummySummary()

    monkeypatch.setattr(cli, "open_session", lambda: DummySession())
    monkeypatch.setattr(cli, "build_client", lambda: DummyClient())
    monkeypatch.setattr(cli, "UploadService", DummyService)

    result = runner.invoke(cli.app, ["upload-open-batches", "--limit-per-batch", "3"])

    assert result.exit_code == 0
    assert "Processed 2 batches and completed 5 items." in result.stdout
    assert calls["continue_on_error"] is True
    assert calls["limit_per_batch"] == 3
