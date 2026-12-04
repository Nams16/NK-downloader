"""Media-processing service built on top of yt-dlp.

Responsibilities:
* fetch metadata for publicly accessible media (no cookies / credentials are ever used),
* expose a curated list of download options,
* download a selected option into an isolated temporary directory.
"""

from __future__ import annotations

import asyncio
import logging
import shutil
import tempfile
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from yt_dlp import YoutubeDL
from yt_dlp.utils import DownloadError, ExtractorError

from app.core.config import Settings
from app.core.errors import (
    AccessRestrictedError,
    AppError,
    ContentUnavailableError,
    ExtractionError,
    FileTooLargeError,
    InvalidFormatError,
    ServerBusyError,
    UnsupportedContentError,
)
from app.schemas import FormatOption, MediaInfo, MediaItem
from app.services.format_builder import build_options, selector_for_option
from app.services.url_validator import ParsedMediaUrl, Platform

logger = logging.getLogger(__name__)

YdlFactory = Callable[[dict[str, Any]], Any]

_RESTRICTED_MARKERS = (
    "private",
    "login",
    "log in",
    "sign in",
    "signin",
    "cookies",
    "age-restricted",
    "age restricted",
    "confirm your age",
    "members-only",
    "members only",
    "authentication",
    "not available in your country",
    "geo restricted",
    "geo-restricted",
)
_UNAVAILABLE_MARKERS = (
    "unavailable",
    "not found",
    "404",
    "removed",
    "does not exist",
    "deleted",
    "terminated",
)


def ffmpeg_is_available() -> bool:
    return shutil.which("ffmpeg") is not None


def map_ytdlp_error(exc: Exception) -> AppError:
    """Translate yt-dlp errors into user friendly application errors."""
    message = str(exc).lower()
    if "drm" in message:
        return AccessRestrictedError("This media is DRM protected and cannot be downloaded.")
    if "there is no video in this post" in message:
        return UnsupportedContentError(
            "This post does not contain a downloadable video. Image-only posts are not supported."
        )
    if "live event" in message or "is live" in message or "premieres in" in message:
        return UnsupportedContentError("Live streams and upcoming premieres are not supported.")
    if "requested format is not available" in message:
        return InvalidFormatError()
    if any(marker in message for marker in _RESTRICTED_MARKERS):
        return AccessRestrictedError()
    if any(marker in message for marker in _UNAVAILABLE_MARKERS):
        return ContentUnavailableError()
    return ExtractionError()


@dataclass
class DownloadResult:
    path: Path
    filename: str
    workdir: Path

    def cleanup(self) -> None:
        shutil.rmtree(self.workdir, ignore_errors=True)


class _TTLCache:
    def __init__(self, ttl_seconds: float, max_items: int = 256) -> None:
        self.ttl = ttl_seconds
        self.max_items = max_items
        self._data: dict[str, tuple[float, Any]] = {}
        self._lock = threading.Lock()

    def get(self, key: str) -> Any | None:
        if self.ttl <= 0:
            return None
        with self._lock:
            entry = self._data.get(key)
            if entry is None:
                return None
            expires, value = entry
            if expires < time.monotonic():
                del self._data[key]
                return None
            return value

    def set(self, key: str, value: Any) -> None:
        if self.ttl <= 0:
            return
        with self._lock:
            if len(self._data) >= self.max_items:
                oldest = min(self._data, key=lambda k: self._data[k][0])
                del self._data[oldest]
            self._data[key] = (time.monotonic() + self.ttl, value)


class MediaService:
    def __init__(
        self,
        settings: Settings,
        ydl_factory: YdlFactory = YoutubeDL,
        ffmpeg_available: bool | None = None,
    ) -> None:
        self.settings = settings
        self._ydl_factory = ydl_factory
        self.ffmpeg_available = ffmpeg_is_available() if ffmpeg_available is None else ffmpeg_available
        self._cache = _TTLCache(settings.metadata_cache_ttl_seconds)
        self._download_slots = asyncio.Semaphore(settings.max_concurrent_downloads)

    # ------------------------------------------------------------------ yt-dlp helpers
    def _base_params(self) -> dict[str, Any]:
        return {
            "quiet": True,
            "no_warnings": True,
            "noprogress": True,
            "logger": logging.getLogger("yt_dlp"),
            "socket_timeout": self.settings.extraction_timeout_seconds,
            # Never use credentials, cookies or user configuration: public media only.
            "cookiefile": None,
            "usenetrc": False,
            "username": None,
            "password": None,
            "allow_unplayable_formats": False,
            "check_formats": False,
            "noplaylist": True,
            "playlistend": 20,
            "geo_bypass": False,
            "max_filesize": self.settings.max_filesize_bytes,
            "cachedir": False,
        }

    def _params_for(self, parsed: ParsedMediaUrl) -> dict[str, Any]:
        params = self._base_params()
        if parsed.platform is Platform.INSTAGRAM:
            # Instagram carousels are exposed as playlists.
            params["noplaylist"] = False
        return params

    def _extract(self, parsed: ParsedMediaUrl) -> dict[str, Any]:
        with self._ydl_factory(self._params_for(parsed)) as ydl:
            info = ydl.extract_info(parsed.canonical_url, download=False)
            return ydl.sanitize_info(info) if hasattr(ydl, "sanitize_info") else info

    # ------------------------------------------------------------------ public API
    async def get_info(self, parsed: ParsedMediaUrl) -> MediaInfo:
        cached = self._cache.get(parsed.canonical_url)
        if cached is not None:
            return cached

        logger.info("Fetching metadata platform=%s id=%s", parsed.platform.value, parsed.media_id)
        try:
            raw = await asyncio.wait_for(
                asyncio.to_thread(self._extract, parsed),
                timeout=self.settings.extraction_timeout_seconds * 2,
            )
        except asyncio.TimeoutError as exc:
            raise ExtractionError("The platform took too long to respond. Please try again.") from exc
        except (DownloadError, ExtractorError) as exc:
            logger.warning("Metadata extraction failed for %s: %s", parsed.canonical_url, exc)
            raise map_ytdlp_error(exc) from exc

        info = self._to_media_info(parsed, raw)
        self._cache.set(parsed.canonical_url, info)
        return info

    def _to_media_info(self, parsed: ParsedMediaUrl, raw: dict[str, Any]) -> MediaInfo:
        if not raw:
            raise ContentUnavailableError()
        if raw.get("is_live") or raw.get("live_status") in {"is_live", "is_upcoming"}:
            raise UnsupportedContentError("Live streams and upcoming premieres are not supported.")

        is_playlist = raw.get("_type") == "playlist"
        entries = [e for e in (raw.get("entries") or []) if e] if is_playlist else [raw]
        title = str(raw.get("title") or raw.get("description") or parsed.media_id)[:300]

        items: list[MediaItem] = []
        for index, entry in enumerate(entries):
            options = build_options(
                entry.get("formats") or ([entry] if entry.get("url") else []),
                ffmpeg_available=self.ffmpeg_available,
                max_filesize=self.settings.max_filesize_bytes,
            )
            if not options:
                continue
            items.append(
                MediaItem(
                    index=index,
                    title=str(entry.get("title") or f"{title} ({index + 1})")[:300],
                    thumbnail=entry.get("thumbnail"),
                    duration=entry.get("duration"),
                    options=options,
                )
            )

        if not items:
            raise UnsupportedContentError(
                "No downloadable media was found. The content may be protected, image-only or too large."
            )

        first = entries[0] if entries else raw
        return MediaInfo(
            platform=parsed.platform.value,
            content_type=parsed.content_type,
            media_id=parsed.media_id,
            url=parsed.canonical_url,
            title=title,
            uploader=raw.get("uploader") or raw.get("channel") or first.get("uploader"),
            thumbnail=raw.get("thumbnail") or first.get("thumbnail"),
            duration=raw.get("duration") if not is_playlist else None,
            is_carousel=is_playlist and len(items) > 1,
            items=items,
        )

    def find_option(self, info: MediaInfo, item_index: int, option_id: str) -> FormatOption:
        for item in info.items:
            if item.index == item_index:
                for option in item.options:
                    if option.id == option_id:
                        return option
                raise InvalidFormatError()
        raise InvalidFormatError("The selected media item does not exist.")

    async def download(self, parsed: ParsedMediaUrl, item_index: int, option_id: str) -> DownloadResult:
        info = await self.get_info(parsed)
        option = self.find_option(info, item_index, option_id)
        if option.filesize and option.filesize > self.settings.max_filesize_bytes:
            raise FileTooLargeError()

        try:
            await asyncio.wait_for(self._download_slots.acquire(), timeout=10)
        except asyncio.TimeoutError as exc:
            raise ServerBusyError() from exc
        try:
            logger.info(
                "Downloading platform=%s id=%s item=%s option=%s",
                parsed.platform.value,
                parsed.media_id,
                item_index,
                option_id,
            )
            return await asyncio.to_thread(self._download_sync, parsed, info, item_index, option)
        finally:
            self._download_slots.release()

    def _download_sync(
        self, parsed: ParsedMediaUrl, info: MediaInfo, item_index: int, option: FormatOption
    ) -> DownloadResult:
        plan = selector_for_option(option)
        base_dir = self.settings.download_dir
        if base_dir is not None:
            base_dir.mkdir(parents=True, exist_ok=True)
        workdir = Path(tempfile.mkdtemp(prefix="nkd-", dir=base_dir))

        params = self._params_for(parsed)
        params.update(
            {
                "format": plan.selector,
                "paths": {"home": str(workdir), "temp": str(workdir)},
                "outtmpl": "%(title).80B [%(id)s].%(ext)s",
                "windowsfilenames": True,
                "overwrites": True,
            }
        )
        if parsed.platform is Platform.INSTAGRAM:
            # Select a single carousel entry (ignored for single-media posts).
            params["playlist_items"] = str(item_index + 1)
        if plan.merge:
            params["merge_output_format"] = "mp4/mkv"
        if plan.extract_mp3:
            params["postprocessors"] = [
                {"key": "FFmpegExtractAudio", "preferredcodec": "mp3", "preferredquality": "192"}
            ]

        try:
            with self._ydl_factory(params) as ydl:
                ydl.download([parsed.canonical_url])
        except (DownloadError, ExtractorError) as exc:
            shutil.rmtree(workdir, ignore_errors=True)
            logger.warning("Download failed for %s: %s", parsed.canonical_url, exc)
            raise map_ytdlp_error(exc) from exc
        except Exception:
            shutil.rmtree(workdir, ignore_errors=True)
            raise

        files = [
            p for p in workdir.iterdir() if p.is_file() and not p.name.endswith((".part", ".ytdl", ".temp"))
        ]
        if not files:
            shutil.rmtree(workdir, ignore_errors=True)
            # yt-dlp silently skips files that exceed ``max_filesize``.
            raise FileTooLargeError()
        path = max(files, key=lambda p: p.stat().st_size)
        if path.stat().st_size > self.settings.max_filesize_bytes:
            shutil.rmtree(workdir, ignore_errors=True)
            raise FileTooLargeError()
        logger.info("Download ready %s (%d bytes)", path.name, path.stat().st_size)
        return DownloadResult(path=path, filename=path.name, workdir=workdir)
