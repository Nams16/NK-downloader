"""HTTP routes for the v1 API."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import FileResponse, Response
from starlette.background import BackgroundTask

from app import __version__
from app.core.config import Settings
from app.core.errors import RateLimitedError
from app.core.rate_limit import SlidingWindowRateLimiter
from app.schemas import ApiResponse, HealthInfo, InfoRequest, MediaInfo
from app.services.media_service import MediaService
from app.services.thumbnail_service import fetch_thumbnail
from app.services.url_validator import Platform, parse_media_url

router = APIRouter(prefix="/api/v1")


def get_settings_dep(request: Request) -> Settings:
    return request.app.state.settings


def get_media_service(request: Request) -> MediaService:
    return request.app.state.media_service


def client_ip(request: Request) -> str:
    settings: Settings = request.app.state.settings
    if settings.trust_proxy_headers:
        forwarded = request.headers.get("x-forwarded-for")
        if forwarded:
            # The proxy appends the address it saw, so the last entry is the only trustworthy one;
            # earlier entries may be forged by the client.
            last = forwarded.split(",")[-1].strip()
            if last:
                return last
    return request.client.host if request.client else "unknown"


def _enforce(limiter: SlidingWindowRateLimiter, request: Request) -> None:
    allowed, retry_after = limiter.hit(client_ip(request))
    if not allowed:
        raise RateLimitedError(details={"retry_after_seconds": round(retry_after, 1)})


def rate_limit(request: Request) -> None:
    _enforce(request.app.state.rate_limiter, request)


def thumbnail_rate_limit(request: Request) -> None:
    _enforce(request.app.state.thumbnail_rate_limiter, request)


SettingsDep = Annotated[Settings, Depends(get_settings_dep)]
MediaServiceDep = Annotated[MediaService, Depends(get_media_service)]


@router.get("/health", response_model=ApiResponse[HealthInfo], tags=["system"])
async def health(settings: SettingsDep, service: MediaServiceDep) -> ApiResponse[HealthInfo]:
    return ApiResponse(
        success=True,
        data=HealthInfo(
            status="ok",
            version=__version__,
            ffmpeg_available=service.ffmpeg_available,
            supported_platforms=[p.value for p in Platform],
            max_filesize_mb=settings.max_filesize_mb,
        ),
    )


@router.post(
    "/info",
    response_model=ApiResponse[MediaInfo],
    dependencies=[Depends(rate_limit)],
    tags=["media"],
)
async def media_info(
    payload: InfoRequest, settings: SettingsDep, service: MediaServiceDep
) -> ApiResponse[MediaInfo]:
    parsed = parse_media_url(payload.url, settings.max_url_length)
    info = await service.get_info(parsed)
    return ApiResponse(success=True, data=info)


@router.get(
    "/download",
    dependencies=[Depends(rate_limit)],
    tags=["media"],
    response_class=FileResponse,
    responses={200: {"description": "The media file as an attachment."}},
)
async def download(
    settings: SettingsDep,
    service: MediaServiceDep,
    url: Annotated[str, Query(min_length=1, max_length=4096)],
    option: Annotated[str, Query(min_length=1, max_length=80)],
    item: Annotated[int, Query(ge=0, le=100)] = 0,
) -> FileResponse:
    parsed = parse_media_url(url, settings.max_url_length)
    result = await service.download(parsed, item, option)
    return FileResponse(
        result.path,
        filename=result.filename,
        media_type="application/octet-stream",
        background=BackgroundTask(result.cleanup),
    )


@router.get("/thumbnail", dependencies=[Depends(thumbnail_rate_limit)], tags=["media"])
async def thumbnail(url: Annotated[str, Query(min_length=1, max_length=4096)]) -> Response:
    content, content_type = await fetch_thumbnail(url)
    return Response(
        content=content,
        media_type=content_type,
        headers={"Cache-Control": "public, max-age=3600"},
    )
