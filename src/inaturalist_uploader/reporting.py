from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .constants import (
    DASHBOARD_STATUS_COMPLETED,
    DASHBOARD_STATUS_FAILED,
    DASHBOARD_STATUS_ORDER,
    DASHBOARD_STATUS_PENDING,
    DASHBOARD_STATUS_UPLOADING,
)
from .enums import UploadStatus
from .models import UploadBatch, UploadItem
from .service import ACTIVE_UPLOAD_STATUSES


@dataclass(slots=True)
class StatusCount:
    status: str
    count: int


@dataclass(slots=True)
class BatchProgress:
    id: int
    name: str
    source_dir: str
    project_name: str | None
    site_name: str | None
    survey_date: str | None
    status: str
    display_status: str
    image_count: int
    video_count: int
    unsupported_count: int
    completed_items: int
    failed_items: int
    pending_items: int
    uploading_items: int
    total_items: int


@dataclass(slots=True)
class DashboardSnapshot:
    total_batches: int
    total_items: int
    status_counts: list[StatusCount]
    batches: list[BatchProgress]
    failed_items: list[UploadItem]


def build_dashboard_snapshot(session: Session) -> DashboardSnapshot:
    total_batches = session.scalar(select(func.count()).select_from(UploadBatch)) or 0
    total_items = session.scalar(select(func.count()).select_from(UploadItem)) or 0

    batches = [
        _build_batch_progress(batch)
        for batch in session.scalars(select(UploadBatch).order_by(UploadBatch.id.desc())).all()
    ]
    batch_status_totals = {
        status: sum(1 for batch in batches if batch.display_status == status)
        for status in DASHBOARD_STATUS_ORDER
    }
    status_counts = [StatusCount(status=status, count=batch_status_totals[status]) for status in DASHBOARD_STATUS_ORDER]

    failed_items = session.scalars(
        select(UploadItem)
        .where(UploadItem.status == UploadStatus.FAILED)
        .order_by(UploadItem.updated_at.desc())
        .limit(20)
    ).all()

    return DashboardSnapshot(
        total_batches=total_batches,
        total_items=total_items,
        status_counts=status_counts,
        batches=batches,
        failed_items=failed_items,
    )


def _build_batch_progress(batch: UploadBatch) -> BatchProgress:
    completed_items = sum(1 for item in batch.items if item.status == UploadStatus.COMPLETED)
    failed_items = sum(1 for item in batch.items if item.status == UploadStatus.FAILED)
    pending_items = sum(1 for item in batch.items if item.status == UploadStatus.PENDING)
    uploading_items = sum(1 for item in batch.items if item.status in ACTIVE_UPLOAD_STATUSES)
    total_items = len(batch.items)

    return BatchProgress(
        id=batch.id,
        name=batch.name,
        source_dir=batch.source_dir,
        project_name=batch.project_name,
        site_name=batch.site_name,
        survey_date=batch.survey_date,
        status=batch.status,
        display_status=_select_display_status(
            total_items=total_items,
            completed_items=completed_items,
            failed_items=failed_items,
            pending_items=pending_items,
            uploading_items=uploading_items,
        ),
        image_count=batch.image_count,
        video_count=batch.video_count,
        unsupported_count=batch.unsupported_count,
        completed_items=completed_items,
        failed_items=failed_items,
        pending_items=pending_items,
        uploading_items=uploading_items,
        total_items=total_items,
    )


def _select_display_status(
    *,
    total_items: int,
    completed_items: int,
    failed_items: int,
    pending_items: int,
    uploading_items: int,
) -> str:
    if failed_items > 0:
        return DASHBOARD_STATUS_FAILED
    if total_items == 0 or pending_items == total_items:
        return DASHBOARD_STATUS_PENDING
    if completed_items == total_items:
        return DASHBOARD_STATUS_COMPLETED
    if uploading_items > 0 or completed_items > 0:
        return DASHBOARD_STATUS_UPLOADING
    return DASHBOARD_STATUS_PENDING
