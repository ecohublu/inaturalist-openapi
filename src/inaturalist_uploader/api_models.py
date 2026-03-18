from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel


class StatusCountResponse(BaseModel):
    status: str
    count: int


class BatchSummaryResponse(BaseModel):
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


class FailedItemResponse(BaseModel):
    id: int
    batch_id: int
    file_path: str
    retry_count: int
    error_message: str | None


class DashboardResponse(BaseModel):
    total_batches: int
    total_items: int
    status_counts: list[StatusCountResponse]
    batches: list[BatchSummaryResponse]
    failed_items: list[FailedItemResponse]


class BatchDetailResponse(BaseModel):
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
    created_at: datetime | None
    started_at: datetime | None
    finished_at: datetime | None
