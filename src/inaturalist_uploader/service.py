from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import re

from sqlalchemy import select
from sqlalchemy.orm import Session

from .client import InaturalistClient
from .constants import BATCH_STATUS_COMPLETED, BATCH_STATUS_FAILED, BATCH_STATUS_PENDING
from .enums import UploadStatus
from .models import InaturalistRecord, UploadBatch, UploadItem
from .scanner import scan_photo, summarize_folder_media


DATE_FOLDER_PATTERN = re.compile(r"^\d{8}$")
ACTIVE_UPLOAD_STATUSES = {
    UploadStatus.OBSERVATION_CREATED,
    UploadStatus.PHOTO_UPLOADED,
    UploadStatus.PROJECT_ADDED,
}
OPEN_ITEM_STATUSES = (UploadStatus.PENDING, UploadStatus.FAILED)
OPEN_BATCH_STATUSES = (BATCH_STATUS_PENDING, BATCH_STATUS_FAILED)


@dataclass(slots=True)
class ScanSummary:
    batch_id: int
    created_count: int
    skipped_duplicates: int
    video_count: int
    unsupported_count: int
    skipped_existing_folder: bool


@dataclass(slots=True)
class TreeScanSummary:
    created_batches: int
    skipped_existing_folders: int
    skipped_invalid_folders: int
    created_items: int
    duplicate_items: int
    video_files: int
    unsupported_files: int


@dataclass(slots=True)
class BatchUploadSummary:
    processed_batches: int
    completed_items: int


@dataclass(slots=True)
class BatchDetail:
    id: int
    name: str
    source_dir: str
    project_id: int | None
    project_name: str | None
    site_name: str | None
    survey_date: str | None
    status: str
    image_count: int
    video_count: int
    unsupported_count: int
    total_items: int
    completed_items: int
    failed_items: int
    pending_items: int
    uploading_items: int
    created_at: object
    started_at: object
    finished_at: object


class BatchRegistry:
    def __init__(self, session: Session):
        self.session = session

    def create_batch(self, name: str, source_dir: str, project_id: int | None = None) -> UploadBatch:
        batch = UploadBatch(name=name, source_dir=source_dir, project_id=project_id, status=BATCH_STATUS_PENDING)
        self.session.add(batch)
        self.session.flush()
        return batch

    def scan_directory(self, source_dir: Path, *, batch_name: str, project_id: int | None = None) -> ScanSummary:
        return self._register_folder_batch(
            source_dir=source_dir,
            batch_name=batch_name,
            project_id=project_id,
            project_name=None,
            site_name=None,
            survey_date=None,
        )

    def scan_tree(self, root_dir: Path, *, project_id: int | None = None) -> TreeScanSummary:
        created_batches = 0
        skipped_existing_folders = 0
        skipped_invalid_folders = 0
        created_items = 0
        duplicate_items = 0
        video_files = 0
        unsupported_files = 0

        for project_dir in sorted(path for path in root_dir.iterdir() if path.is_dir()):
            for site_dir in sorted(path for path in project_dir.iterdir() if path.is_dir()):
                for survey_dir in sorted(path for path in site_dir.iterdir() if path.is_dir()):
                    if not DATE_FOLDER_PATTERN.match(survey_dir.name):
                        skipped_invalid_folders += 1
                        continue

                    summary = self._register_folder_batch(
                        source_dir=survey_dir,
                        batch_name=f"{project_dir.name}-{site_dir.name}-{survey_dir.name}",
                        project_id=project_id,
                        project_name=project_dir.name,
                        site_name=site_dir.name,
                        survey_date=survey_dir.name,
                    )
                    if summary.skipped_existing_folder:
                        skipped_existing_folders += 1
                        continue

                    created_batches += 1
                    created_items += summary.created_count
                    duplicate_items += summary.skipped_duplicates
                    video_files += summary.video_count
                    unsupported_files += summary.unsupported_count

        return TreeScanSummary(
            created_batches=created_batches,
            skipped_existing_folders=skipped_existing_folders,
            skipped_invalid_folders=skipped_invalid_folders,
            created_items=created_items,
            duplicate_items=duplicate_items,
            video_files=video_files,
            unsupported_files=unsupported_files,
        )

    def list_batches(self) -> list[UploadBatch]:
        return self.session.scalars(select(UploadBatch).order_by(UploadBatch.id.desc())).all()

    def get_batch(self, batch_id: int) -> UploadBatch | None:
        return self.session.get(UploadBatch, batch_id)

    def _register_folder_batch(
        self,
        *,
        source_dir: Path,
        batch_name: str,
        project_id: int | None,
        project_name: str | None,
        site_name: str | None,
        survey_date: str | None,
    ) -> ScanSummary:
        existing_batch = self.session.scalar(select(UploadBatch).where(UploadBatch.source_dir == str(source_dir)))
        if existing_batch is not None:
            return ScanSummary(
                batch_id=existing_batch.id,
                created_count=0,
                skipped_duplicates=0,
                video_count=existing_batch.video_count,
                unsupported_count=existing_batch.unsupported_count,
                skipped_existing_folder=True,
            )

        media_summary = summarize_folder_media(source_dir)
        batch = self.create_batch(batch_name, str(source_dir), project_id)
        batch.project_name = project_name
        batch.site_name = site_name
        batch.survey_date = survey_date
        batch.image_count = len(media_summary.image_files)
        batch.video_count = len(media_summary.video_files)
        batch.unsupported_count = len(media_summary.unsupported_files)

        created_count = 0
        skipped_duplicates = 0
        seen_hashes: set[str] = set()

        for path in media_summary.image_files:
            scanned = scan_photo(path)
            if scanned.file_hash in seen_hashes:
                skipped_duplicates += 1
                continue

            existing_item = self.session.scalar(select(UploadItem).where(UploadItem.file_hash == scanned.file_hash))
            if existing_item is not None:
                skipped_duplicates += 1
                continue

            item = UploadItem(
                batch_id=batch.id,
                file_path=str(scanned.file_path),
                file_hash=scanned.file_hash,
                observed_at=scanned.observed_at,
                status=UploadStatus.PENDING,
            )
            self.session.add(item)
            seen_hashes.add(scanned.file_hash)
            created_count += 1

        self.session.flush()
        return ScanSummary(
            batch_id=batch.id,
            created_count=created_count,
            skipped_duplicates=skipped_duplicates,
            video_count=batch.video_count,
            unsupported_count=batch.unsupported_count,
            skipped_existing_folder=False,
        )


class BatchUploader:
    def __init__(self, session: Session, client: InaturalistClient):
        self.session = session
        self.client = client

    def upload_pending_batch(
        self,
        batch_id: int,
        *,
        continue_on_error: bool = False,
        limit: int | None = None,
    ) -> list[int]:
        items = self.session.scalars(
            select(UploadItem)
            .where(UploadItem.batch_id == batch_id, UploadItem.status.in_(OPEN_ITEM_STATUSES))
            .order_by(UploadItem.id)
        ).all()
        if limit is not None:
            items = items[:limit]

        completed: list[int] = []
        for item in items:
            try:
                self.process_item(item)
                completed.append(item.id)
            except Exception:
                if not continue_on_error:
                    raise

        self._refresh_batch_status(batch_id)
        return completed

    def upload_open_batches(
        self,
        *,
        continue_on_error: bool = False,
        limit_per_batch: int | None = None,
    ) -> BatchUploadSummary:
        batch_ids = self.session.scalars(
            select(UploadBatch.id)
            .where(UploadBatch.status.in_(OPEN_BATCH_STATUSES))
            .order_by(UploadBatch.id)
        ).all()

        processed_batches = 0
        completed_items = 0
        for batch_id in batch_ids:
            completed = self.upload_pending_batch(
                batch_id=batch_id,
                continue_on_error=continue_on_error,
                limit=limit_per_batch,
            )
            if completed or self.session.get(UploadBatch, batch_id) is not None:
                processed_batches += 1
                completed_items += len(completed)

        return BatchUploadSummary(processed_batches=processed_batches, completed_items=completed_items)

    def process_item(self, item: UploadItem) -> UploadItem:
        record = item.inaturalist_record
        if record is None:
            record = InaturalistRecord(upload_item=item)
            self.session.add(record)

        try:
            if record.observation_id is None:
                payload = self.client.create_observation(
                    observed_at=item.observed_at.isoformat() if item.observed_at else "",
                    latitude=item.latitude,
                    longitude=item.longitude,
                    species_guess=item.taxon_name_raw,
                )
                observation_id = self.client.extract_id(payload)
                if observation_id is None:
                    raise RuntimeError("Could not extract observation ID from response.")
                record.observation_id = observation_id
                record.response_payload = self.client.dump_payload(payload)
                item.status = UploadStatus.OBSERVATION_CREATED
                item.error_message = None
                self.session.flush()

            if record.photo_id is None:
                payload = self.client.upload_photo(
                    observation_id=record.observation_id,
                    file_path=Path(item.file_path),
                )
                photo_id = self.client.extract_id(payload)
                if photo_id is not None:
                    record.photo_id = photo_id
                record.response_payload = self.client.dump_payload(payload)
                item.status = UploadStatus.PHOTO_UPLOADED
                self.session.flush()

            self._attach_project(item, record)

            item.status = UploadStatus.COMPLETED
            item.error_message = None
            return item
        except Exception as exc:
            item.retry_count += 1
            item.status = UploadStatus.FAILED
            item.error_message = str(exc)
            self.session.flush()
            raise

    def _attach_project(self, item: UploadItem, record: InaturalistRecord) -> None:
        project_id = item.batch.project_id
        if project_id is None or record.project_id is not None:
            return

        project_payload = self.client.get_project(project_id)
        project_type = UploadService._extract_project_type(project_payload)
        if project_type == "collection":
            record.project_id = project_id
            record.response_payload = self.client.dump_payload(project_payload)
            item.status = UploadStatus.PROJECT_ADDED
            self.session.flush()
            return

        payload = self.client.add_observation_to_project(
            project_id=project_id,
            observation_id=record.observation_id,
        )
        record.project_id = project_id
        record.response_payload = self.client.dump_payload(payload)
        item.status = UploadStatus.PROJECT_ADDED
        self.session.flush()

    def _refresh_batch_status(self, batch_id: int) -> None:
        batch = self.session.get(UploadBatch, batch_id)
        if batch is None:
            return

        statuses = {item.status for item in batch.items}
        if statuses and statuses == {UploadStatus.COMPLETED}:
            batch.status = BATCH_STATUS_COMPLETED
        elif UploadStatus.FAILED in statuses:
            batch.status = BATCH_STATUS_FAILED
        else:
            batch.status = BATCH_STATUS_PENDING
        self.session.flush()


class UploadService:
    def __init__(self, session: Session, client: InaturalistClient | None = None):
        self.session = session
        self.client = client
        self.registry = BatchRegistry(session)
        self.uploader = BatchUploader(session, client) if client is not None else None

    def create_batch(self, name: str, source_dir: str, project_id: int | None = None) -> UploadBatch:
        return self.registry.create_batch(name=name, source_dir=source_dir, project_id=project_id)

    def scan_tree(self, root_dir: Path, *, project_id: int | None = None) -> TreeScanSummary:
        return self.registry.scan_tree(root_dir=root_dir, project_id=project_id)

    def scan_directory(self, source_dir: Path, *, batch_name: str, project_id: int | None = None) -> ScanSummary:
        return self.registry.scan_directory(source_dir=source_dir, batch_name=batch_name, project_id=project_id)

    def list_batches(self) -> list[UploadBatch]:
        return self.registry.list_batches()

    def get_batch_detail(self, batch_id: int) -> BatchDetail | None:
        batch = self.registry.get_batch(batch_id)
        if batch is None:
            return None

        completed_items = sum(1 for item in batch.items if item.status == UploadStatus.COMPLETED)
        failed_items = sum(1 for item in batch.items if item.status == UploadStatus.FAILED)
        pending_items = sum(1 for item in batch.items if item.status == UploadStatus.PENDING)
        uploading_items = sum(1 for item in batch.items if item.status in ACTIVE_UPLOAD_STATUSES)

        return BatchDetail(
            id=batch.id,
            name=batch.name,
            source_dir=batch.source_dir,
            project_id=batch.project_id,
            project_name=batch.project_name,
            site_name=batch.site_name,
            survey_date=batch.survey_date,
            status=batch.status,
            image_count=batch.image_count,
            video_count=batch.video_count,
            unsupported_count=batch.unsupported_count,
            total_items=len(batch.items),
            completed_items=completed_items,
            failed_items=failed_items,
            pending_items=pending_items,
            uploading_items=uploading_items,
            created_at=batch.created_at,
            started_at=batch.started_at,
            finished_at=batch.finished_at,
        )

    def upload_pending_batch(
        self,
        batch_id: int,
        *,
        continue_on_error: bool = False,
        limit: int | None = None,
    ) -> list[int]:
        return self._require_uploader().upload_pending_batch(
            batch_id=batch_id,
            continue_on_error=continue_on_error,
            limit=limit,
        )

    def upload_open_batches(
        self,
        *,
        continue_on_error: bool = False,
        limit_per_batch: int | None = None,
    ) -> BatchUploadSummary:
        return self._require_uploader().upload_open_batches(
            continue_on_error=continue_on_error,
            limit_per_batch=limit_per_batch,
        )

    def process_item(self, item: UploadItem) -> UploadItem:
        return self._require_uploader().process_item(item)

    def _require_uploader(self) -> BatchUploader:
        if self.uploader is None:
            raise RuntimeError("An authenticated iNaturalist client is required for uploads.")
        return self.uploader

    @staticmethod
    def _extract_project_type(payload: dict) -> str | None:
        if isinstance(payload.get("project_type"), str):
            return payload["project_type"]
        results = payload.get("results")
        if isinstance(results, list) and results:
            first = results[0]
            if isinstance(first, dict):
                project_type = first.get("project_type")
                if isinstance(project_type, str):
                    return project_type
        return None
