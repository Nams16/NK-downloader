import type { ApiEnvelope, ApiErrorBody, HealthInfo, MediaInfo } from '../types'
import { filenameFromContentDisposition } from '../utils/format'

const API_BASE = (import.meta.env.VITE_API_BASE_URL ?? '').replace(/\/$/, '')

export class ApiError extends Error {
  readonly code: string
  readonly status: number
  readonly details?: Record<string, unknown> | null

  constructor(status: number, body: ApiErrorBody) {
    super(body.message)
    this.name = 'ApiError'
    this.code = body.code
    this.status = status
    this.details = body.details
  }
}

const NETWORK_ERROR: ApiErrorBody = {
  code: 'NETWORK_ERROR',
  message: 'Could not reach the server. Check your connection and try again.',
}

async function readError(response: Response): Promise<ApiError> {
  try {
    const body = (await response.json()) as ApiEnvelope<unknown>
    if (body?.error?.message) return new ApiError(response.status, body.error)
  } catch {
    // Non JSON response (e.g. proxy error page)
  }
  return new ApiError(response.status, {
    code: 'HTTP_ERROR',
    message: `The server responded with an error (${response.status}). Please try again.`,
  })
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response
  try {
    response = await fetch(`${API_BASE}${path}`, init)
  } catch (error) {
    if ((error as Error).name === 'AbortError') throw error
    throw new ApiError(0, NETWORK_ERROR)
  }
  if (!response.ok) throw await readError(response)
  const body = (await response.json()) as ApiEnvelope<T>
  if (!body.success || body.data == null) {
    throw new ApiError(response.status, body.error ?? { code: 'UNKNOWN', message: 'Unexpected response.' })
  }
  return body.data
}

export function fetchHealth(signal?: AbortSignal): Promise<HealthInfo> {
  return request<HealthInfo>('/api/v1/health', { signal })
}

export function fetchMediaInfo(url: string, signal?: AbortSignal): Promise<MediaInfo> {
  return request<MediaInfo>('/api/v1/info', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ url }),
    signal,
  })
}

export function thumbnailUrl(src: string | null | undefined): string | undefined {
  if (!src) return undefined
  return `${API_BASE}/api/v1/thumbnail?url=${encodeURIComponent(src)}`
}

export function downloadUrl(url: string, item: number, option: string): string {
  const params = new URLSearchParams({ url, item: String(item), option })
  return `${API_BASE}/api/v1/download?${params.toString()}`
}

export interface DownloadCallbacks {
  /** Called once the server has prepared the file and starts streaming it. */
  onStart?: (totalBytes: number | null) => void
  onProgress?: (receivedBytes: number, totalBytes: number | null) => void
}

export interface DownloadedFile {
  blob: Blob
  filename: string
}

/** Download a media file while reporting progress. */
export async function downloadMedia(
  url: string,
  item: number,
  option: string,
  callbacks: DownloadCallbacks = {},
  signal?: AbortSignal,
): Promise<DownloadedFile> {
  let response: Response
  try {
    response = await fetch(downloadUrl(url, item, option), { signal })
  } catch (error) {
    if ((error as Error).name === 'AbortError') throw error
    throw new ApiError(0, NETWORK_ERROR)
  }
  if (!response.ok) throw await readError(response)

  const lengthHeader = response.headers.get('Content-Length')
  const total = lengthHeader && Number(lengthHeader) > 0 ? Number(lengthHeader) : null
  const filename = filenameFromContentDisposition(response.headers.get('Content-Disposition'))
  const type = response.headers.get('Content-Type') ?? 'application/octet-stream'
  callbacks.onStart?.(total)

  if (!response.body) {
    const blob = await response.blob()
    callbacks.onProgress?.(blob.size, total)
    return { blob, filename }
  }

  const reader = response.body.getReader()
  const chunks: BlobPart[] = []
  let received = 0
  for (;;) {
    const { done, value } = await reader.read()
    if (done) break
    chunks.push(value)
    received += value.byteLength
    callbacks.onProgress?.(received, total)
  }
  return { blob: new Blob(chunks, { type }), filename }
}

/** Trigger the browser "save file" behaviour for a Blob. */
export function saveBlob(blob: Blob, filename: string): void {
  const objectUrl = URL.createObjectURL(blob)
  const anchor = document.createElement('a')
  anchor.href = objectUrl
  anchor.download = filename
  anchor.rel = 'noopener'
  document.body.appendChild(anchor)
  anchor.click()
  anchor.remove()
  setTimeout(() => URL.revokeObjectURL(objectUrl), 30_000)
}
