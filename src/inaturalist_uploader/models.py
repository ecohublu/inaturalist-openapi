from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, Enum, ForeignKey, Integer, String, Text, UniqueConstraint, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

from .enums import UploadStatus


class Base(DeclarativeBase):
    pass


class UploadBatch(Base):
    __tablename__ = "upload_batches"
    __table_args__ = (UniqueConstraint("source_dir", name="uq_upload_batches_source_dir"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    source_dir: Mapped[str] = mapped_column(Text, nullable=False)
    project_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    project_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    site_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    survey_date: Mapped[str | None] = mapped_column(String(8), nullable=True)
    image_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    video_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    unsupported_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    status: Mapped[str] = mapped_column(String(50), default="pending", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    items: Mapped[list[UploadItem]] = relationship(back_populates="batch", cascade="all, delete-orphan")


class UploadItem(Base):
    __tablename__ = "upload_items"
    __table_args__ = (UniqueConstraint("file_hash", name="uq_upload_items_file_hash"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    batch_id: Mapped[int] = mapped_column(ForeignKey("upload_batches.id"), nullable=False)
    file_path: Mapped[str] = mapped_column(Text, nullable=False)
    file_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    observed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    latitude: Mapped[str | None] = mapped_column(String(64), nullable=True)
    longitude: Mapped[str | None] = mapped_column(String(64), nullable=True)
    taxon_name_raw: Mapped[str | None] = mapped_column(String(255), nullable=True)
    status: Mapped[UploadStatus] = mapped_column(Enum(UploadStatus), default=UploadStatus.PENDING, nullable=False)
    retry_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    batch: Mapped[UploadBatch] = relationship(back_populates="items")
    inaturalist_record: Mapped[InaturalistRecord | None] = relationship(
        back_populates="upload_item",
        cascade="all, delete-orphan",
        uselist=False,
    )


class InaturalistRecord(Base):
    __tablename__ = "inaturalist_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    upload_item_id: Mapped[int] = mapped_column(ForeignKey("upload_items.id"), unique=True, nullable=False)
    observation_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    photo_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    project_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    uploaded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    response_payload: Mapped[str | None] = mapped_column(Text, nullable=True)

    upload_item: Mapped[UploadItem] = relationship(back_populates="inaturalist_record")
