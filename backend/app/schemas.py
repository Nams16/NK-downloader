"""Pydantic models describing the public API contract."""

from __future__ import annotations

from typing import Any, Generic, Literal, TypeVar

from pydantic import BaseModel, Field

T = TypeVar("T")


class ErrorBody(BaseModel):
    code: str
    message: str
    details: dict[str, Any] | None = None


class ApiResponse(BaseModel, Generic[T]):
    """Uniform response envelope used by every JSON endpoint."""

    success: bool
    data: T | None = None
    error: ErrorBody | None = None


class InfoRequest(BaseModel):
    url: str = Field(..., min_length=1, max_length=4096, examples=["https://youtu.be/dQw4w9WgXcQ"])


class FormatOption(BaseModel):
    id: str = Field(..., description="Opaque option identifier to pass to the download endpoint.")
    kind: Literal["video", "audio"]
    label: str
    ext: str
    quality: str
    height: int | None = None
    fps: float | None = None
    bitrate_kbps: float | None = None
    filesize: int | None = Field(None, description="Exact or approximate size in bytes, if known.")
    filesize_approximate: bool = False
    has_audio: bool = True
    note: str | None = None


class MediaItem(BaseModel):
    index: int
    title: str
    thumbnail: str | None = None
    duration: float | None = None
    options: list[FormatOption]


class MediaInfo(BaseModel):
    platform: Literal["youtube", "instagram"]
    content_type: str
    media_id: str
    url: str
    title: str
    uploader: str | None = None
    thumbnail: str | None = None
    duration: float | None = None
    is_carousel: bool = False
    items: list[MediaItem]


class HealthInfo(BaseModel):
    status: Literal["ok"]
    version: str
    ffmpeg_available: bool
    supported_platforms: list[str]
    max_filesize_mb: int
