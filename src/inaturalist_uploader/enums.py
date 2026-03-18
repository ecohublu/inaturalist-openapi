from enum import StrEnum


class UploadStatus(StrEnum):
    PENDING = "pending"
    OBSERVATION_CREATED = "observation_created"
    PHOTO_UPLOADED = "photo_uploaded"
    PROJECT_ADDED = "project_added"
    COMPLETED = "completed"
    FAILED = "failed"
    SKIPPED = "skipped"
