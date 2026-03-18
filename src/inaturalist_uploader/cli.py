from __future__ import annotations

from pathlib import Path
from contextlib import contextmanager

import typer
from sqlalchemy.orm import Session

from .client import InaturalistClient
from .config import load_settings
from .db import create_session_factory, init_db
from .service import UploadService

app = typer.Typer(help="Track and upload local photos to iNaturalist.")


def build_client():
    settings = load_settings()
    if not settings.inaturalist_access_token:
        raise typer.BadParameter("INATURALIST_ACCESS_TOKEN is required for upload commands.")
    return InaturalistClient(
        base_url=settings.inaturalist_base_url,
        access_token=settings.inaturalist_access_token,
        timeout_seconds=settings.request_timeout_seconds,
    )


def open_session() -> Session:
    settings = load_settings()
    factory = create_session_factory(settings.database_url)
    return factory()


@contextmanager
def managed_session():
    session = open_session()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


@contextmanager
def managed_upload_service():
    with managed_session() as session:
        client = build_client()
        try:
            yield UploadService(session, client)
        finally:
            client.close()


@app.command("init-db")
def init_db_command() -> None:
    """Create uploader tables."""
    settings = load_settings()
    init_db(settings.database_url)
    typer.echo("Database initialized.")


@app.command("scan")
def scan_command(
    source_dir: Path = typer.Argument(..., exists=True, file_okay=False, dir_okay=True),
    batch_name: str = typer.Option(..., "--batch-name"),
    project_id: int | None = typer.Option(None, "--project-id"),
) -> None:
    """Scan a directory and register upload items."""
    with managed_session() as session:
        service = UploadService(session)
        summary = service.scan_directory(source_dir, batch_name=batch_name, project_id=project_id)
        if summary.skipped_existing_folder:
            typer.echo(
                f"Batch {summary.batch_id} already exists for {source_dir}. "
                f"Skipped re-scan, keeping recorded media counts: "
                f"{summary.video_count} videos, {summary.unsupported_count} unsupported files."
            )
        else:
            typer.echo(
                f"Batch {summary.batch_id} created. Added {summary.created_count} items, "
                f"skipped {summary.skipped_duplicates} duplicates, "
                f"found {summary.video_count} videos and {summary.unsupported_count} unsupported files."
            )


@app.command("scan-tree")
def scan_tree_command(
    root_dir: Path = typer.Argument(..., exists=True, file_okay=False, dir_okay=True),
    project_id: int | None = typer.Option(None, "--project-id"),
) -> None:
    """
    Scan a root folder structured as project/site/YYYYMMDD and create one batch per date folder.
    """
    with managed_session() as session:
        service = UploadService(session)
        summary = service.scan_tree(root_dir, project_id=project_id)
        typer.echo(
            "Created "
            f"{summary.created_batches} batches, added {summary.created_items} image items, "
            f"skipped {summary.skipped_existing_folders} existing folders, "
            f"skipped {summary.skipped_invalid_folders} invalid folders, "
            f"found {summary.video_files} videos and {summary.unsupported_files} unsupported files."
        )


@app.command("list-batches")
def list_batches_command() -> None:
    """List registered batches and their current status."""
    with managed_session() as session:
        service = UploadService(session)
        batches = service.list_batches()
        if not batches:
            typer.echo("No batches found.")
            return

        for batch in batches:
            detail = service.get_batch_detail(batch.id)
            assert detail is not None
            typer.echo(
                " | ".join(
                    [
                        f"#{detail.id}",
                        detail.project_name or detail.name,
                        detail.site_name or "-",
                        detail.survey_date or "-",
                        detail.status,
                        f"items={detail.total_items}",
                        f"done={detail.completed_items}",
                        f"uploading={detail.uploading_items}",
                        f"pending={detail.pending_items}",
                        f"failed={detail.failed_items}",
                    ]
                )
            )


@app.command("show-batch")
def show_batch_command(batch_id: int) -> None:
    """Show detailed information for one batch."""
    with managed_session() as session:
        service = UploadService(session)
        detail = service.get_batch_detail(batch_id)
        if detail is None:
            raise typer.BadParameter(f"Batch {batch_id} was not found.")

        lines = [
            f"Batch ID: {detail.id}",
            f"Name: {detail.name}",
            f"Project: {detail.project_name or '-'}",
            f"Site: {detail.site_name or '-'}",
            f"Survey Date: {detail.survey_date or '-'}",
            f"Project ID: {detail.project_id or '-'}",
            f"Source Dir: {detail.source_dir}",
            f"Status: {detail.status}",
            f"Image Count: {detail.image_count}",
            f"Video Count: {detail.video_count}",
            f"Unsupported Count: {detail.unsupported_count}",
            f"Total Items: {detail.total_items}",
            f"Completed Items: {detail.completed_items}",
            f"Uploading Items: {detail.uploading_items}",
            f"Pending Items: {detail.pending_items}",
            f"Failed Items: {detail.failed_items}",
            f"Created At: {detail.created_at}",
            f"Started At: {detail.started_at or '-'}",
            f"Finished At: {detail.finished_at or '-'}",
        ]
        typer.echo("\n".join(lines))


@app.command("upload-batch")
def upload_batch_command(
    batch_id: int,
    limit: int | None = typer.Option(None, "--limit"),
    continue_on_error: bool = typer.Option(False, "--continue-on-error"),
) -> None:
    """Upload pending items in a batch."""
    with managed_upload_service() as service:
        completed = service.upload_pending_batch(batch_id, continue_on_error=continue_on_error, limit=limit)
        typer.echo(f"Completed {len(completed)} items in batch {batch_id}.")


@app.command("retry-failed")
def retry_failed_command(
    batch_id: int,
    limit: int | None = typer.Option(None, "--limit"),
) -> None:
    """Retry failed items in a batch."""
    upload_batch_command(batch_id=batch_id, limit=limit, continue_on_error=True)


@app.command("upload-open-batches")
def upload_open_batches_command(
    limit_per_batch: int | None = typer.Option(None, "--limit-per-batch"),
    continue_on_error: bool = typer.Option(True, "--continue-on-error/--stop-on-error"),
) -> None:
    """Upload all batches currently marked pending or failed."""
    with managed_upload_service() as service:
        summary = service.upload_open_batches(
            continue_on_error=continue_on_error,
            limit_per_batch=limit_per_batch,
        )
        typer.echo(
            f"Processed {summary.processed_batches} batches and completed "
            f"{summary.completed_items} items."
        )


if __name__ == "__main__":
    app()
