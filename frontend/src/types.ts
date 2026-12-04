export type Platform = 'youtube' | 'instagram'

export interface FormatOption {
  id: string
  kind: 'video' | 'audio'
  label: string
  ext: string
  quality: string
  height: number | null
  fps: number | null
  bitrate_kbps: number | null
  filesize: number | null
  filesize_approximate: boolean
  has_audio: boolean
  note: string | null
}

export interface MediaItem {
  index: number
  title: string
  thumbnail: string | null
  duration: number | null
  options: FormatOption[]
}

export interface MediaInfo {
  platform: Platform
  content_type: string
  media_id: string
  url: string
  title: string
  uploader: string | null
  thumbnail: string | null
  duration: number | null
  is_carousel: boolean
  items: MediaItem[]
}

export interface HealthInfo {
  status: 'ok'
  version: string
  ffmpeg_available: boolean
  supported_platforms: Platform[]
  max_filesize_mb: number
}

export interface ApiErrorBody {
  code: string
  message: string
  details?: Record<string, unknown> | null
}

export interface ApiEnvelope<T> {
  success: boolean
  data: T | null
  error: ApiErrorBody | null
}

export type DownloadPhase = 'preparing' | 'downloading' | 'done' | 'error'

export interface DownloadState {
  key: string
  phase: DownloadPhase
  /** 0..1 when the total size is known, otherwise null (indeterminate). */
  progress: number | null
  receivedBytes: number
  message?: string
}
