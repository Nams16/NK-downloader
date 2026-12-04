"""Proxy for thumbnails so that platform CDNs that block cross-origin embedding still render.

Only HTTPS URLs on an allow-list of platform image CDNs are fetched; redirects are not
followed and only image responses below a size limit are relayed.
"""

from __future__ import annotations

import logging
from urllib.parse import urlsplit, urlunsplit

import httpx

from app.core.errors import AppError, InvalidUrlError

logger = logging.getLogger(__name__)

ALLOWED_THUMBNAIL_HOST_SUFFIXES = (
    "ytimg.com",
    "ggpht.com",
    "cdninstagram.com",
    "fbcdn.net",
)
MAX_THUMBNAIL_BYTES = 5 * 1024 * 1024
# SVG is deliberately excluded because it can carry scripts.
ALLOWED_IMAGE_TYPES = frozenset({"image/jpeg", "image/png", "image/webp", "image/gif", "image/avif"})


class ThumbnailError(AppError):
    status_code = 502
    code = "THUMBNAIL_UNAVAILABLE"
    default_message = "The thumbnail could not be loaded."


def validate_thumbnail_url(url: str) -> str:
    try:
        parts = urlsplit(url)
        port = parts.port
    except ValueError as exc:
        raise InvalidUrlError("Invalid thumbnail URL.") from exc
    host = (parts.hostname or "").lower()
    if (
        parts.scheme != "https"
        or parts.username is not None
        or parts.password is not None
        or port not in (None, 443)
        or not host
        or not any(host == s or host.endswith("." + s) for s in ALLOWED_THUMBNAIL_HOST_SUFFIXES)
    ):
        raise InvalidUrlError("Thumbnail host is not allowed.")
    # Rebuild from validated components (drops credentials, ports and fragments).
    return urlunsplit(("https", host, parts.path or "/", parts.query, ""))


async def fetch_thumbnail(url: str, timeout: float = 10.0) -> tuple[bytes, str]:
    safe_url = validate_thumbnail_url(url)
    try:
        async with httpx.AsyncClient(timeout=timeout, follow_redirects=False) as client:
            async with client.stream("GET", safe_url) as response:
                content_type = response.headers.get("content-type", "").split(";")[0].strip()
                if response.status_code != 200 or content_type not in ALLOWED_IMAGE_TYPES:
                    raise ThumbnailError()
                chunks: list[bytes] = []
                total = 0
                async for chunk in response.aiter_bytes():
                    total += len(chunk)
                    if total > MAX_THUMBNAIL_BYTES:
                        raise ThumbnailError("The thumbnail is too large.")
                    chunks.append(chunk)
                return b"".join(chunks), content_type
    except httpx.HTTPError as exc:
        logger.info("Thumbnail fetch failed: %s", exc)
        raise ThumbnailError() from exc
