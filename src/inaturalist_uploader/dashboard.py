from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

from .api_models import BatchDetailResponse, BatchSummaryResponse, DashboardResponse, FailedItemResponse, StatusCountResponse
from .config import load_settings
from .constants import DASHBOARD_REFRESH_SECONDS
from .db import create_session_factory, session_scope
from .reporting import build_dashboard_snapshot
from .service import UploadService


app = FastAPI(title="iNaturalist Uploader Dashboard")
templates = Jinja2Templates(directory=str(Path(__file__).with_name("templates")))


def _session_factory():
    settings = load_settings()
    return create_session_factory(settings.database_url)


@app.get("/", response_class=HTMLResponse)
def dashboard(request: Request):
    with session_scope(_session_factory()) as session:
        snapshot = build_dashboard_snapshot(session)
        return templates.TemplateResponse(
            request,
            "dashboard.html",
            {
                "snapshot": snapshot,
                "refresh_seconds": DASHBOARD_REFRESH_SECONDS,
            },
        )


@app.get("/api/dashboard", response_model=DashboardResponse)
def dashboard_api() -> DashboardResponse:
    with session_scope(_session_factory()) as session:
        snapshot = build_dashboard_snapshot(session)
        return DashboardResponse(
            total_batches=snapshot.total_batches,
            total_items=snapshot.total_items,
            status_counts=[
                StatusCountResponse(status=item.status, count=item.count)
                for item in snapshot.status_counts
            ],
            batches=[
                BatchSummaryResponse(
                    id=batch.id,
                    name=batch.name,
                    source_dir=batch.source_dir,
                    project_name=batch.project_name,
                    site_name=batch.site_name,
                    survey_date=batch.survey_date,
                    status=batch.status,
                    display_status=batch.display_status,
                    image_count=batch.image_count,
                    video_count=batch.video_count,
                    unsupported_count=batch.unsupported_count,
                    completed_items=batch.completed_items,
                    failed_items=batch.failed_items,
                    pending_items=batch.pending_items,
                    uploading_items=batch.uploading_items,
                    total_items=batch.total_items,
                )
                for batch in snapshot.batches
            ],
            failed_items=[
                FailedItemResponse(
                    id=item.id,
                    batch_id=item.batch_id,
                    file_path=item.file_path,
                    retry_count=item.retry_count,
                    error_message=item.error_message,
                )
                for item in snapshot.failed_items
            ],
        )


@app.get("/api/batches", response_model=list[BatchSummaryResponse])
def list_batches_api(status: str | None = Query(default=None)) -> list[BatchSummaryResponse]:
    with session_scope(_session_factory()) as session:
        snapshot = build_dashboard_snapshot(session)
        batches = snapshot.batches
        if status:
            batches = [batch for batch in batches if batch.display_status == status or batch.status == status]

        return [
            BatchSummaryResponse(
                id=batch.id,
                name=batch.name,
                source_dir=batch.source_dir,
                project_name=batch.project_name,
                site_name=batch.site_name,
                survey_date=batch.survey_date,
                status=batch.status,
                display_status=batch.display_status,
                image_count=batch.image_count,
                video_count=batch.video_count,
                unsupported_count=batch.unsupported_count,
                completed_items=batch.completed_items,
                failed_items=batch.failed_items,
                pending_items=batch.pending_items,
                uploading_items=batch.uploading_items,
                total_items=batch.total_items,
            )
            for batch in batches
        ]


@app.get("/api/batches/{batch_id}", response_model=BatchDetailResponse)
def batch_detail_api(batch_id: int) -> BatchDetailResponse:
    with session_scope(_session_factory()) as session:
        detail = UploadService(session).get_batch_detail(batch_id)
        if detail is None:
            raise HTTPException(status_code=404, detail=f"Batch {batch_id} not found")

        return BatchDetailResponse(
            id=detail.id,
            name=detail.name,
            source_dir=detail.source_dir,
            project_id=detail.project_id,
            project_name=detail.project_name,
            site_name=detail.site_name,
            survey_date=detail.survey_date,
            status=detail.status,
            image_count=detail.image_count,
            video_count=detail.video_count,
            unsupported_count=detail.unsupported_count,
            total_items=detail.total_items,
            completed_items=detail.completed_items,
            failed_items=detail.failed_items,
            pending_items=detail.pending_items,
            uploading_items=detail.uploading_items,
            created_at=detail.created_at,
            started_at=detail.started_at,
            finished_at=detail.finished_at,
        )
