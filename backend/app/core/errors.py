"""Application specific exceptions mapped to API error responses."""

from __future__ import annotations


class AppError(Exception):
    """Base error carrying an HTTP status code and a stable, machine readable code."""

    status_code: int = 400
    code: str = "BAD_REQUEST"
    default_message: str = "The request could not be processed."

    def __init__(self, message: str | None = None, *, details: dict | None = None) -> None:
        self.message = message or self.default_message
        self.details = details
        super().__init__(self.message)


class InvalidUrlError(AppError):
    status_code = 422
    code = "INVALID_URL"
    default_message = "Please enter a valid URL."


class UnsupportedPlatformError(AppError):
    status_code = 422
    code = "UNSUPPORTED_PLATFORM"
    default_message = "Only Instagram and YouTube links are supported."


class UnsupportedContentError(AppError):
    status_code = 422
    code = "UNSUPPORTED_CONTENT"
    default_message = "This type of content is not supported."


class ContentUnavailableError(AppError):
    status_code = 404
    code = "CONTENT_UNAVAILABLE"
    default_message = "The media could not be found or is no longer available."


class AccessRestrictedError(AppError):
    status_code = 403
    code = "ACCESS_RESTRICTED"
    default_message = (
        "This media is private, age-restricted or requires signing in. "
        "Only publicly accessible media can be downloaded."
    )


class InvalidFormatError(AppError):
    status_code = 422
    code = "INVALID_FORMAT"
    default_message = "The selected format is not available for this media."


class FileTooLargeError(AppError):
    status_code = 413
    code = "FILE_TOO_LARGE"
    default_message = "The selected file exceeds the maximum allowed size."


class RateLimitedError(AppError):
    status_code = 429
    code = "RATE_LIMITED"
    default_message = "Too many requests. Please wait a moment and try again."


class ServerBusyError(AppError):
    status_code = 503
    code = "SERVER_BUSY"
    default_message = "The server is busy processing other downloads. Please try again shortly."


class ExtractionError(AppError):
    status_code = 502
    code = "EXTRACTION_FAILED"
    default_message = "Could not retrieve media from the platform. Please try again later."
