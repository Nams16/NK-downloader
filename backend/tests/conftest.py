from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app
from app.services.media_service import MediaService

YOUTUBE_INFO: dict[str, Any] = {
    "id": "dQw4w9WgXcQ",
    "title": "Sample video",
    "uploader": "Sample channel",
    "duration": 212,
    "thumbnail": "https://i.ytimg.com/vi/dQw4w9WgXcQ/maxresdefault.jpg",
    "formats": [
        {"format_id": "sb0", "ext": "mhtml", "format_note": "storyboard", "vcodec": "none", "acodec": "none"},
        {
            "format_id": "140",
            "ext": "m4a",
            "vcodec": "none",
            "acodec": "mp4a.40.2",
            "abr": 129.5,
            "filesize": 3_400_000,
        },
        {
            "format_id": "251",
            "ext": "webm",
            "vcodec": "none",
            "acodec": "opus",
            "abr": 135.0,
            "filesize": 3_500_000,
        },
        {
            "format_id": "18",
            "ext": "mp4",
            "vcodec": "avc1.42001E",
            "acodec": "mp4a.40.2",
            "height": 360,
            "width": 640,
            "fps": 25,
            "tbr": 500,
            "filesize": 13_000_000,
        },
        {
            "format_id": "137",
            "ext": "mp4",
            "vcodec": "avc1.640028",
            "acodec": "none",
            "height": 1080,
            "width": 1920,
            "fps": 25,
            "vbr": 4000,
            "filesize": 80_000_000,
        },
        {
            "format_id": "248",
            "ext": "webm",
            "vcodec": "vp9",
            "acodec": "none",
            "height": 1080,
            "width": 1920,
            "fps": 25,
            "vbr": 2500,
            "filesize": 50_000_000,
        },
        {
            "format_id": "136",
            "ext": "mp4",
            "vcodec": "avc1.4d401f",
            "acodec": "none",
            "height": 720,
            "width": 1280,
            "fps": 25,
            "vbr": 2000,
            "filesize": 40_000_000,
        },
        {
            "format_id": "drm1",
            "ext": "mp4",
            "vcodec": "avc1",
            "acodec": "none",
            "height": 2160,
            "has_drm": True,
        },
    ],
}

INSTAGRAM_CAROUSEL: dict[str, Any] = {
    "_type": "playlist",
    "id": "Cabc123",
    "title": "Post by someone",
    "uploader": "someone",
    "entries": [
        {
            "id": "1",
            "title": "Video 1",
            "thumbnail": "https://scontent.cdninstagram.com/a.jpg",
            "duration": 10,
            "formats": [
                {"format_id": "1", "ext": "mp4", "width": 1080, "height": 1350, "url": "https://x/1.mp4"}
            ],
        },
        {
            "id": "2",
            "title": "Video 2",
            "thumbnail": "https://scontent.cdninstagram.com/b.jpg",
            "duration": 8,
            "formats": [
                {"format_id": "2", "ext": "mp4", "width": 720, "height": 1280, "url": "https://x/2.mp4"}
            ],
        },
    ],
}


class FakeYDL:
    """Minimal stand-in for ``yt_dlp.YoutubeDL``."""

    calls: list[dict[str, Any]] = []

    def __init__(self, params: dict[str, Any], info: Any = None, download_hook: Callable | None = None):
        self.params = params
        self.info = info
        self.download_hook = download_hook
        FakeYDL.calls.append(params)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def extract_info(self, url: str, download: bool = False):
        if isinstance(self.info, Exception):
            raise self.info
        return self.info

    def sanitize_info(self, info):
        return info

    def download(self, urls):
        if self.download_hook:
            self.download_hook(self.params, urls)
        return 0


def make_factory(info: Any, download_hook: Callable | None = None):
    def factory(params):
        return FakeYDL(params, info, download_hook)

    return factory


def write_file_hook(name: str = "Sample video [dQw4w9WgXcQ].mp4", content: bytes = b"video-bytes"):
    def hook(params, urls):
        Path(params["paths"]["home"], name).write_bytes(content)

    return hook


@pytest.fixture(autouse=True)
def _reset_calls():
    FakeYDL.calls = []
    yield


@pytest.fixture
def settings(tmp_path) -> Settings:
    return Settings(
        _env_file=None,
        rate_limit_requests=100,
        metadata_cache_ttl_seconds=0,
        download_dir=tmp_path / "downloads",
        cors_origins=["http://localhost:5173"],
    )


@pytest.fixture
def make_client(settings):
    def _make(info: Any = YOUTUBE_INFO, download_hook=None, ffmpeg=True, **overrides) -> TestClient:
        cfg = settings.model_copy(update=overrides)
        service = MediaService(cfg, ydl_factory=make_factory(info, download_hook), ffmpeg_available=ffmpeg)
        return TestClient(create_app(cfg, service))

    return _make
