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
