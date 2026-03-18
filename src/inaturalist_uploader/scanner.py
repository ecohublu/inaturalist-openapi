from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path


SUPPORTED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
VIDEO_EXTENSIONS = {".mp4", ".mov", ".avi", ".m4v", ".mts", ".mkv", ".wmv"}


@dataclass(slots=True)
class ScannedPhoto:
    file_path: Path
    file_hash: str
    observed_at: datetime


@dataclass(slots=True)
class FolderMediaSummary:
    image_files: list[Path]
    video_files: list[Path]
    unsupported_files: list[Path]


def iter_photo_files(source_dir: Path) -> list[Path]:
    return sorted(
        path for path in source_dir.rglob("*") if path.is_file() and path.suffix.lower() in SUPPORTED_EXTENSIONS
    )


def summarize_folder_media(source_dir: Path) -> FolderMediaSummary:
    image_files: list[Path] = []
    video_files: list[Path] = []
    unsupported_files: list[Path] = []

    for path in sorted(source_dir.rglob("*")):
        if not path.is_file():
            continue
        suffix = path.suffix.lower()
        if suffix in SUPPORTED_EXTENSIONS:
            image_files.append(path)
        elif suffix in VIDEO_EXTENSIONS:
            video_files.append(path)
        else:
            unsupported_files.append(path)

    return FolderMediaSummary(
        image_files=image_files,
        video_files=video_files,
        unsupported_files=unsupported_files,
    )


def hash_file(path: Path) -> str:
    digest = sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def scan_photo(path: Path) -> ScannedPhoto:
    observed_at = datetime.fromtimestamp(path.stat().st_mtime, tz=timezone.utc)
    return ScannedPhoto(file_path=path, file_hash=hash_file(path), observed_at=observed_at)
