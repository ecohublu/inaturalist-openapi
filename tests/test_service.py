from pathlib import Path

from inaturalist_uploader.enums import UploadStatus
from inaturalist_uploader.models import UploadItem
from inaturalist_uploader.service import UploadService


class StubClient:
    def get_project(self, project_id: int):
        return {"results": [{"id": project_id, "project_type": "traditional"}]}

    def create_observation(self, **_: object):
        return {"results": [{"id": 101}]}

    def upload_photo(self, **_: object):
        return {"id": 202}

    def add_observation_to_project(self, **_: object):
        return {"id": 303}

    @staticmethod
    def extract_id(payload):
        if "id" in payload:
            return payload["id"]
        return payload["results"][0]["id"]

    @staticmethod
    def dump_payload(payload):
        return str(payload)


class FailingPhotoClient(StubClient):
    def upload_photo(self, **_: object):
        raise RuntimeError("upload failed")


class CollectionProjectClient(StubClient):
    def __init__(self):
        self.add_called = False

    def get_project(self, project_id: int):
        return {"results": [{"id": project_id, "project_type": "collection"}]}

    def add_observation_to_project(self, **_: object):
        self.add_called = True
        return {"id": 999}


def test_scan_directory_skips_duplicate_hashes(session, tmp_path: Path) -> None:
    photo_a = tmp_path / "a.jpg"
    photo_b = tmp_path / "b.jpg"
    photo_a.write_bytes(b"same")
    photo_b.write_bytes(b"same")

    service = UploadService(session)
    summary = service.scan_directory(tmp_path, batch_name="batch-1")
    session.commit()

    assert summary.created_count == 1
    assert summary.skipped_duplicates == 1
    assert summary.skipped_existing_folder is False


def test_scan_directory_skips_existing_folder(session, tmp_path: Path) -> None:
    photo = tmp_path / "a.jpg"
    photo.write_bytes(b"same")

    service = UploadService(session)
    first = service.scan_directory(tmp_path, batch_name="batch-1")
    session.commit()
    second = service.scan_directory(tmp_path, batch_name="batch-2")

    assert first.created_count == 1
    assert second.batch_id == first.batch_id
    assert second.created_count == 0
    assert second.skipped_existing_folder is True


def test_process_item_completes_status_flow(session, tmp_path: Path) -> None:
    photo = tmp_path / "a.jpg"
    photo.write_bytes(b"content")

    service = UploadService(session)
    summary = service.scan_directory(tmp_path, batch_name="batch-1", project_id=9)
    session.flush()

    item = session.get(UploadItem, 1)
    upload_service = UploadService(session, StubClient())
    upload_service.process_item(item)
    session.commit()

    assert summary.created_count == 1
    assert item.status == UploadStatus.COMPLETED
    assert item.inaturalist_record is not None
    assert item.inaturalist_record.observation_id == 101
    assert item.inaturalist_record.photo_id == 202
    assert item.inaturalist_record.project_id == 9


def test_process_item_marks_failure_and_retries(session, tmp_path: Path) -> None:
    photo = tmp_path / "a.jpg"
    photo.write_bytes(b"content")

    service = UploadService(session)
    service.scan_directory(tmp_path, batch_name="batch-1")
    session.flush()

    item = session.get(UploadItem, 1)
    upload_service = UploadService(session, FailingPhotoClient())

    try:
        upload_service.process_item(item)
    except RuntimeError:
        pass

    assert item.status == UploadStatus.FAILED
    assert item.retry_count == 1
    assert item.error_message == "upload failed"


def test_process_item_skips_manual_add_for_collection_project(session, tmp_path: Path) -> None:
    photo = tmp_path / "a.jpg"
    photo.write_bytes(b"content")

    service = UploadService(session)
    service.scan_directory(tmp_path, batch_name="batch-1", project_id=281532)
    session.flush()

    item = session.get(UploadItem, 1)
    client = CollectionProjectClient()
    upload_service = UploadService(session, client)
    upload_service.process_item(item)

    assert item.status == UploadStatus.COMPLETED
    assert item.inaturalist_record.project_id == 281532
    assert client.add_called is False


def test_upload_pending_batch_continues_on_error(session, tmp_path: Path) -> None:
    good = tmp_path / "good.jpg"
    bad = tmp_path / "bad.jpg"
    good.write_bytes(b"good")
    bad.write_bytes(b"bad")

    service = UploadService(session)
    summary = service.scan_directory(tmp_path, batch_name="batch-1")
    session.flush()

    class MixedClient(StubClient):
        def upload_photo(self, **kwargs: object):
            file_path = kwargs["file_path"]
            if str(file_path).endswith("bad.jpg"):
                raise RuntimeError("bad upload")
            return {"id": 999}

    upload_service = UploadService(session, MixedClient())
    completed = upload_service.upload_pending_batch(summary.batch_id, continue_on_error=True)

    statuses = {Path(item.file_path).name: item.status for item in session.query(UploadItem).all()}

    assert len(completed) == 1
    assert statuses["good.jpg"] == UploadStatus.COMPLETED
    assert statuses["bad.jpg"] == UploadStatus.FAILED


def test_scan_tree_creates_batches_for_project_site_date_structure(session, tmp_path: Path) -> None:
    folder = tmp_path / "project-a" / "site-1" / "20260318"
    folder.mkdir(parents=True)
    (folder / "img1.jpg").write_bytes(b"img1")
    (folder / "clip1.mp4").write_bytes(b"video")
    (folder / "notes.txt").write_text("ignore", encoding="utf-8")

    service = UploadService(session)
    summary = service.scan_tree(tmp_path, project_id=281532)
    session.commit()

    item = session.get(UploadItem, 1)

    assert summary.created_batches == 1
    assert summary.created_items == 1
    assert summary.video_files == 1
    assert summary.unsupported_files == 1
    assert item.batch.project_name == "project-a"
    assert item.batch.site_name == "site-1"
    assert item.batch.survey_date == "20260318"


def test_scan_tree_skips_existing_folder_batches(session, tmp_path: Path) -> None:
    folder = tmp_path / "project-a" / "site-1" / "20260318"
    folder.mkdir(parents=True)
    (folder / "img1.jpg").write_bytes(b"img1")

    service = UploadService(session)
    first = service.scan_tree(tmp_path, project_id=281532)
    session.commit()
    second = service.scan_tree(tmp_path, project_id=281532)
    session.commit()

    assert first.created_batches == 1
    assert second.created_batches == 0
    assert second.skipped_existing_folders == 1


def test_upload_open_batches_processes_pending_and_failed_batches(session, tmp_path: Path) -> None:
    first = tmp_path / "batch-a"
    second = tmp_path / "batch-b"
    first.mkdir()
    second.mkdir()
    (first / "a.jpg").write_bytes(b"a")
    (second / "b.jpg").write_bytes(b"b")

    service = UploadService(session)
    summary_a = service.scan_directory(first, batch_name="batch-a")
    summary_b = service.scan_directory(second, batch_name="batch-b")
    session.flush()

    first_item = session.get(UploadItem, 1)
    second_item = session.get(UploadItem, 2)
    second_item.status = UploadStatus.FAILED
    second_item.error_message = "retry me"
    first_item.batch.status = "pending"
    second_item.batch.status = "failed"
    session.flush()

    upload_service = UploadService(session, StubClient())
    upload_summary = upload_service.upload_open_batches()

    assert upload_summary.processed_batches == 2
    assert upload_summary.completed_items == 2
    assert first_item.status == UploadStatus.COMPLETED
    assert second_item.status == UploadStatus.COMPLETED
