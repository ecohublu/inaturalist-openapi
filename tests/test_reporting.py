from pathlib import Path

from inaturalist_uploader.enums import UploadStatus
from inaturalist_uploader.models import UploadBatch, UploadItem
from inaturalist_uploader.reporting import build_dashboard_snapshot


def test_build_dashboard_snapshot_aggregates_batches_and_statuses(session, tmp_path: Path) -> None:
    batch = UploadBatch(
        name="project-a-site-1-20260318",
        source_dir=str(tmp_path / "project-a" / "site-1" / "20260318"),
        project_name="project-a",
        site_name="site-1",
        survey_date="20260318",
        image_count=2,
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
                file_path="a.jpg",
                file_hash="hash-a",
                status=UploadStatus.COMPLETED,
            ),
            UploadItem(
                batch_id=batch.id,
                file_path="b.jpg",
                file_hash="hash-b",
                status=UploadStatus.FAILED,
                error_message="boom",
            ),
        ]
    )
    session.commit()

    snapshot = build_dashboard_snapshot(session)

    assert snapshot.total_batches == 1
    assert snapshot.total_items == 2
    assert snapshot.batches[0].project_name == "project-a"
    assert snapshot.batches[0].site_name == "site-1"
    assert snapshot.batches[0].survey_date == "20260318"
    assert snapshot.batches[0].video_count == 1
    assert snapshot.batches[0].unsupported_count == 1
    assert snapshot.batches[0].display_status == "失敗"
    assert snapshot.batches[0].total_items == 2
    assert snapshot.batches[0].uploading_items == 0
    assert snapshot.failed_items[0].error_message == "boom"
