from pathlib import Path

from inaturalist_uploader.scanner import iter_photo_files, scan_photo, summarize_folder_media


def test_iter_photo_files_filters_supported_extensions(tmp_path: Path) -> None:
    (tmp_path / "a.jpg").write_bytes(b"a")
    (tmp_path / "b.png").write_bytes(b"b")
    (tmp_path / "c.txt").write_text("x", encoding="utf-8")

    files = iter_photo_files(tmp_path)

    assert [path.name for path in files] == ["a.jpg", "b.png"]


def test_scan_photo_returns_hash_and_timestamp(tmp_path: Path) -> None:
    photo = tmp_path / "photo.jpg"
    photo.write_bytes(b"hello-world")

    scanned = scan_photo(photo)

    assert scanned.file_path == photo
    assert len(scanned.file_hash) == 64
    assert scanned.observed_at is not None


def test_summarize_folder_media_separates_images_videos_and_unsupported(tmp_path: Path) -> None:
    (tmp_path / "a.jpg").write_bytes(b"a")
    (tmp_path / "b.mp4").write_bytes(b"b")
    (tmp_path / "c.txt").write_text("x", encoding="utf-8")

    summary = summarize_folder_media(tmp_path)

    assert [path.name for path in summary.image_files] == ["a.jpg"]
    assert [path.name for path in summary.video_files] == ["b.mp4"]
    assert [path.name for path in summary.unsupported_files] == ["c.txt"]
