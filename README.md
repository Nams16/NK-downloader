# NK-downloader

Download and save publicly accessible media with ease.

NK Downloader is a fast, minimal, full-stack web application: paste a public **Instagram** or
**YouTube** link, preview the media (thumbnail, title, duration) and choose from the available
video resolutions or audio-only formats.

| | |
|---|---|
| **YouTube** | Public videos and Shorts · every available resolution · audio-only (M4A/WebM, MP3 with FFmpeg) |
| **Instagram** | Public reels, video posts and **carousel** posts (pick each item) |
| **UX** | Responsive, light/dark mode, platform icons, loading skeletons, download progress bar, clear errors |
| **Safety** | Strict URL allow-list, rate limiting, no cookies/credentials, no DRM or login bypass |

> ⚖️ **Use responsibly.** Only download media that is publicly accessible and that you are
> authorised to save. The app never bypasses private accounts, sign-in or age gates, DRM or any
> other access control, and it never stores credentials or session cookies. Respect copyright and
> each platform's terms of service.

---

## Contents

- [Architecture](#architecture)
- [Tech stack](#tech-stack)
- [Running locally](#running-locally)
- [Configuration](#configuration)
- [API reference](#api-reference)
- [Testing & quality](#testing--quality)
- [Security & compliance](#security--compliance)
- [Architectural decisions](#architectural-decisions)
- [Known limitations](#known-limitations)

## Architecture

```
NK-downloader/
├── backend/                     FastAPI service (Python)
│   ├── app/
│   │   ├── main.py              App factory: middleware, error handlers, static frontend
│   │   ├── schemas.py           Pydantic API models (response envelope, media info, options)
│   │   ├── api/routes.py        HTTP layer: /health, /info, /download, /thumbnail + rate limits
│   │   ├── core/                Cross-cutting concerns
│   │   │   ├── config.py        Settings from environment variables (NKD_*)
│   │   │   ├── errors.py        Typed application errors → HTTP status + error code
│   │   │   ├── logging.py       Logging setup
│   │   │   └── rate_limit.py    In-memory sliding-window rate limiter
│   │   └── services/            Media-processing layer
│   │       ├── url_validator.py Allow-list validation, platform detection, canonical URLs
│   │       ├── format_builder.py yt-dlp formats → curated download options (pure functions)
│   │       ├── media_service.py yt-dlp wrapper: metadata, caching, downloads, error mapping
│   │       └── thumbnail_service.py  Safe thumbnail proxy (CDN allow-list)
│   └── tests/                   pytest suite (yt-dlp is faked; no network needed)
├── frontend/                    React + TypeScript SPA (Vite)
│   └── src/
│       ├── App.tsx              Page composition & state (fetch → choose → download)
│       ├── components/          Reusable UI: UrlForm, MediaCard, FormatList, ProgressBar, Alert, …
│       ├── services/api.ts      Typed API client (envelope parsing, streaming download progress)
│       ├── hooks/useTheme.ts    Light/dark mode with persistence
│       └── utils/format.ts      Formatting & client-side platform detection helpers
├── Dockerfile                   Single image: builds the SPA and serves it from FastAPI (+ FFmpeg)
└── .github/workflows/ci.yml     Lint, test and build both apps
```

Request flow:

```
Browser ──POST /api/v1/info──▶ routes ──▶ url_validator (allow-list + canonical URL)
                                     └──▶ media_service ──▶ yt-dlp (metadata only)
                                                      └──▶ format_builder (curated options)
Browser ──GET /api/v1/download?url&item&option──▶ media_service
        (option re-validated against fresh/cached metadata) ──▶ yt-dlp download into an isolated
        temp dir ──▶ streamed back with Content-Length (progress bar) ──▶ temp dir deleted
```

## Tech stack

- **Backend:** Python 3.10+, [FastAPI](https://fastapi.tiangolo.com/), [yt-dlp](https://github.com/yt-dlp/yt-dlp),
  pydantic-settings, httpx, uvicorn. Optional [FFmpeg](https://ffmpeg.org/) for high resolutions and MP3.
- **Frontend:** React 19, TypeScript, Vite, plain CSS with custom properties (no UI framework), Vitest +
  Testing Library.

## Running locally

### Prerequisites

- Python **3.10+**
- Node.js **20.19+ or 22.12+**
- *(Recommended)* **FFmpeg** on the `PATH`. Without FFmpeg YouTube is limited to formats that already
  contain both audio and video (usually ≤360p) and MP3 conversion is disabled. The UI tells users when
  this is the case.

### 1. Backend

```bash
cd backend
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
cp .env.example .env               # optional – every setting has a sensible default
uvicorn app.main:app --reload --port 8000
```

Interactive API docs: <http://localhost:8000/api/docs>

### 2. Frontend (development)

```bash
cd frontend
npm install
npm run dev
```

Open <http://localhost:5173>. The Vite dev server proxies `/api` to `http://localhost:8000`
(configurable with `VITE_DEV_API_TARGET`).

### 3. Production-like (single process)

```bash
cd frontend && npm ci && npm run build && cd ..
cd backend && NKD_FRONTEND_DIST=../frontend/dist uvicorn app.main:app --port 8000
```

### Docker

```bash
docker build -t nk-downloader .
docker run --rm -p 8000:8000 nk-downloader
# → http://localhost:8000
```

The image includes FFmpeg and runs as a non-root user.

## Configuration

### Backend (`backend/.env` or environment variables)

All variables are optional and prefixed with `NKD_`.

| Variable | Default | Description |
|---|---|---|
| `NKD_ENVIRONMENT` | `development` | Free-form environment name. |
| `NKD_LOG_LEVEL` | `INFO` | `DEBUG`, `INFO`, `WARNING`, `ERROR`. |
| `NKD_CORS_ORIGINS` | `http://localhost:5173` | Comma-separated (or JSON list) of allowed browser origins. |
| `NKD_RATE_LIMIT_REQUESTS` | `30` | Max `/info` + `/download` requests per client IP per window (thumbnails get 5×). |
| `NKD_RATE_LIMIT_WINDOW_SECONDS` | `60` | Rate-limit window length. |
| `NKD_TRUST_PROXY_HEADERS` | `false` | Use the last `X-Forwarded-For` address (the one appended by your proxy) as client IP. Enable **only** behind a single trusted reverse proxy. |
| `NKD_MAX_URL_LENGTH` | `2048` | Maximum accepted URL length. |
| `NKD_MAX_FILESIZE_MB` | `500` | Options larger than this are hidden and downloads are aborted. |
| `NKD_MAX_CONCURRENT_DOWNLOADS` | `3` | Simultaneous server-side downloads; extra requests wait up to 10 s, then get `503`. |
| `NKD_EXTRACTION_TIMEOUT_SECONDS` | `30` | Network timeout passed to yt-dlp (metadata requests time out after 2×). |
| `NKD_METADATA_CACHE_TTL_SECONDS` | `300` | In-memory metadata cache TTL (`0` disables). |
| `NKD_DOWNLOAD_DIR` | system temp | Parent directory for per-request temporary download folders. |
| `NKD_FRONTEND_DIST` | *(unset)* | Path to the built SPA; when set, the API also serves the frontend at `/`. |

### Frontend (`frontend/.env`)

| Variable | Default | Description |
|---|---|---|
| `VITE_API_BASE_URL` | *(empty)* | Absolute API origin when the API is hosted elsewhere (e.g. `https://api.example.com`). Empty = same origin. Remember to add the frontend origin to `NKD_CORS_ORIGINS`. |
| `VITE_DEV_API_TARGET` | `http://localhost:8000` | Backend used by the dev-server proxy. |

No secrets are required by the application.

## API reference

Base path: `/api/v1`. All JSON responses share one envelope:

```json
{ "success": true,  "data": { ... }, "error": null }
{ "success": false, "data": null,   "error": { "code": "INVALID_URL", "message": "…", "details": null } }
```

### `GET /api/v1/health`

```bash
curl http://localhost:8000/api/v1/health
```

```json
{
  "success": true,
  "data": {
    "status": "ok",
    "version": "1.0.0",
    "ffmpeg_available": true,
    "supported_platforms": ["youtube", "instagram"],
    "max_filesize_mb": 500
  },
  "error": null
}
```

### `POST /api/v1/info`

Validates the URL, detects the platform and returns metadata plus download options.

```bash
curl -X POST http://localhost:8000/api/v1/info \
  -H 'Content-Type: application/json' \
  -d '{"url": "https://youtu.be/dQw4w9WgXcQ"}'
```

```json
{
  "success": true,
  "data": {
    "platform": "youtube",
    "content_type": "video",
    "media_id": "dQw4w9WgXcQ",
    "url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
    "title": "Sample video",
    "uploader": "Sample channel",
    "thumbnail": "https://i.ytimg.com/vi/dQw4w9WgXcQ/maxresdefault.jpg",
    "duration": 212.0,
    "is_carousel": false,
    "items": [
      {
        "index": 0,
        "title": "Sample video",
        "thumbnail": "https://i.ytimg.com/vi/dQw4w9WgXcQ/maxresdefault.jpg",
        "duration": 212.0,
        "options": [
          {
            "id": "v:137", "kind": "video", "label": "1080p · MP4", "ext": "mp4", "quality": "1080p",
            "height": 1080, "fps": 25.0, "bitrate_kbps": 4000.0, "filesize": 83400000,
            "filesize_approximate": false, "has_audio": true, "note": "Video merged with best audio"
          },
          {
            "id": "p:18", "kind": "video", "label": "360p · MP4", "ext": "mp4", "quality": "360p",
            "height": 360, "fps": 25.0, "bitrate_kbps": 500.0, "filesize": 13000000,
            "filesize_approximate": false, "has_audio": true, "note": null
          },
          {
            "id": "a:mp3", "kind": "audio", "label": "Audio · MP3", "ext": "mp3", "quality": "192 kbps",
            "height": null, "fps": null, "bitrate_kbps": 192.0, "filesize": null,
            "filesize_approximate": false, "has_audio": true, "note": "Converted from the best available audio"
          },
          {
            "id": "a:140", "kind": "audio", "label": "Audio · M4A", "ext": "m4a", "quality": "130 kbps",
            "height": null, "fps": null, "bitrate_kbps": 129.5, "filesize": 3400000,
            "filesize_approximate": false, "has_audio": true, "note": null
          }
        ]
      }
    ]
  },
  "error": null
}
```

Instagram carousels return one entry in `items` per downloadable media item and `"is_carousel": true`.

Option `id`s are opaque: `p:<id>` (progressive audio+video), `v:<id>` (video merged with best audio,
requires FFmpeg), `a:<id>` (native audio), `a:mp3` (MP3 conversion, requires FFmpeg).

### `GET /api/v1/download?url=…&item=0&option=…`

Downloads the selected option and streams it back as an attachment (with `Content-Length` and
`Content-Disposition`). The option is re-validated against the media metadata, so arbitrary yt-dlp
format selectors cannot be injected.

```bash
curl -OJ "http://localhost:8000/api/v1/download?url=https%3A%2F%2Fyoutu.be%2FdQw4w9WgXcQ&item=0&option=v%3A137"
```

| Query param | Required | Description |
|---|---|---|
| `url` | ✔ | Media URL (any accepted form; it is re-validated and normalised). |
| `option` | ✔ | Option `id` from `/info`. |
| `item` | – | Carousel item `index` (default `0`). |

### `GET /api/v1/thumbnail?url=…`

Proxies a thumbnail image from an allow-listed platform CDN (`*.ytimg.com`, `*.ggpht.com`,
`*.cdninstagram.com`, `*.fbcdn.net`) so that thumbnails render even when the CDN blocks cross-origin
embedding. HTTPS only, no redirects, raster images ≤ 5 MB.

### Error codes

| HTTP | `code` | When |
|---|---|---|
| 422 | `INVALID_URL` | Empty/malformed URL, bad video ID, credentials or custom port in URL. |
| 422 | `UNSUPPORTED_PLATFORM` | Host is not YouTube or Instagram. |
| 422 | `UNSUPPORTED_CONTENT` | Playlists, channels, profiles, stories, live streams, image-only posts. |
| 422 | `INVALID_FORMAT` | Unknown option `id` or carousel `item`. |
| 422 | `VALIDATION_ERROR` | Missing/invalid request parameters (`details.fields` lists them). |
| 403 | `ACCESS_RESTRICTED` | Private, sign-in, age-restricted, members-only, geo-blocked or DRM content. |
| 404 | `CONTENT_UNAVAILABLE` | Removed or non-existent media. |
| 413 | `FILE_TOO_LARGE` | Selected file exceeds `NKD_MAX_FILESIZE_MB`. |
| 429 | `RATE_LIMITED` | Too many requests (`Retry-After` header and `details.retry_after_seconds`). |
| 502 | `EXTRACTION_FAILED` | The platform could not be reached or changed unexpectedly. |
| 503 | `SERVER_BUSY` | All download slots are busy. |
| 500 | `INTERNAL_ERROR` | Unexpected server error (details are logged, not returned). |

Example error:

```bash
curl -X POST http://localhost:8000/api/v1/info -H 'Content-Type: application/json' \
  -d '{"url": "https://vimeo.com/1"}'
```

```json
{
  "success": false,
  "data": null,
  "error": { "code": "UNSUPPORTED_PLATFORM", "message": "Only Instagram and YouTube links are supported.", "details": null }
}
```

## Testing & quality

```bash
# Backend
cd backend
pytest              # unit + API tests (yt-dlp is faked; no network access needed)
ruff check . && ruff format --check .

# Frontend
cd frontend
npm test            # Vitest + Testing Library
npm run lint        # oxlint
npm run build       # type-check + production build
```

The same checks run in GitHub Actions (`.github/workflows/ci.yml`).

## Security & compliance

- **Public media only.** yt-dlp is always invoked with no cookies, no `.netrc`, no username/password
  and no user configuration. Content that requires authentication fails with `ACCESS_RESTRICTED`.
- **No DRM circumvention.** DRM formats are filtered out and DRM errors are surfaced as-is.
- **Safe URL handling.** Only an allow-list of YouTube/Instagram hosts and URL shapes is accepted.
  Credentials, custom ports, control characters and non-HTTP schemes are rejected, and the URL is
  rebuilt from the extracted media ID before it reaches yt-dlp – user query strings never do (prevents
  SSRF and playlist abuse). The thumbnail proxy has its own CDN allow-list, blocks redirects and SVG.
- **No format injection.** Clients send opaque option IDs that are checked against the server-side
  option list and mapped to selectors built from sanitised format IDs.
- **Resource limits.** Per-IP rate limiting, maximum file size, bounded concurrent downloads,
  timeouts and a bounded metadata cache. Each download uses an isolated temp directory that is deleted
  right after the response is sent.
- **No user data stored.** Nothing is persisted; logs contain only platform, media ID and status.
- **Hardening headers.** `X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer`,
  `X-Frame-Options: DENY`; restrictive CORS (configurable origins, `GET`/`POST` only).

## Architectural decisions

1. **FastAPI + yt-dlp.** yt-dlp is the most actively maintained extractor for both platforms and copes
   with frequent site changes; FastAPI gives async I/O, validation and OpenAPI docs for free. Blocking
   yt-dlp calls run in worker threads so the event loop stays responsive.
2. **Server-side download + streaming.** YouTube media URLs are bound to the requesting IP and often
   need merging (separate video/audio streams), so the server downloads (and merges with FFmpeg) and
   streams the final file. `Content-Length` lets the browser show real progress; a "preparing" state
   with an indeterminate bar covers the server-side phase.
3. **Curated options instead of raw formats.** `format_builder` picks the best format per resolution
   (preferring broadly compatible MP4/H.264) plus the best audio per container, hiding storyboards,
   DRM and oversized formats. It is pure and heavily unit-tested.
4. **Canonical URLs & opaque option IDs** keep untrusted input away from yt-dlp (see Security).
5. **Uniform response envelope & typed errors.** Every error is an `AppError` subclass with a stable
   `code`, making frontend handling and API consumers simple.
6. **Single-instance friendly defaults.** In-memory rate limiter and metadata cache keep deployment
   trivial; both are isolated classes that can be swapped for Redis-backed versions when scaling out.
7. **Lightweight frontend.** React + Vite with plain CSS variables (no UI kit) keeps the bundle small
   (~75 kB gzipped JS) while supporting theming, responsiveness and accessibility (labels, roles,
   `aria-live` messages, reduced-motion support).

## Known limitations

- Instagram frequently requires sign-in even for public content when requests come from data-centre
  IPs. Because the app never uses credentials, such requests fail with a clear `ACCESS_RESTRICTED`
  message instead of bypassing the restriction.
- Image-only Instagram posts are not supported (yt-dlp extracts videos only); carousel items that are
  images are skipped.
- Stories, highlights, profiles, playlists, channels and live streams are intentionally unsupported.
- Downloads are buffered in the browser before saving, so very large files use memory proportional
  to their size (bounded by `NKD_MAX_FILESIZE_MB`).
