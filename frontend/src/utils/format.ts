import type { Platform } from '../types'

export function formatDuration(seconds: number | null | undefined): string {
  if (seconds == null || !Number.isFinite(seconds) || seconds < 0) return ''
  const total = Math.round(seconds)
  const h = Math.floor(total / 3600)
  const m = Math.floor((total % 3600) / 60)
  const s = total % 60
  const pad = (n: number) => n.toString().padStart(2, '0')
  return h > 0 ? `${h}:${pad(m)}:${pad(s)}` : `${m}:${pad(s)}`
}

export function formatBytes(bytes: number | null | undefined): string {
  if (bytes == null || !Number.isFinite(bytes) || bytes < 0) return ''
  if (bytes < 1024) return `${bytes} B`
  const units = ['KB', 'MB', 'GB', 'TB']
  let value = bytes / 1024
  let unit = 0
  while (value >= 1024 && unit < units.length - 1) {
    value /= 1024
    unit += 1
  }
  return `${value >= 100 ? value.toFixed(0) : value.toFixed(1)} ${units[unit]}`
}

const YOUTUBE_HOSTS = /^(?:www\.|m\.|music\.)?(?:youtube\.com|youtube-nocookie\.com|youtu\.be)$/i
const INSTAGRAM_HOSTS = /^(?:www\.|m\.)?instagram\.com$/i

/** Best-effort client-side platform detection (the server performs the authoritative validation). */
export function detectPlatform(input: string): Platform | null {
  const value = input.trim()
  if (!value) return null
  try {
    const url = new URL(/^[a-z][a-z0-9+.-]*:\/\//i.test(value) ? value : `https://${value}`)
    const host = url.hostname.replace(/\.$/, '')
    if (YOUTUBE_HOSTS.test(host)) return 'youtube'
    if (INSTAGRAM_HOSTS.test(host)) return 'instagram'
  } catch {
    return null
  }
  return null
}

export function isProbablyUrl(input: string): boolean {
  const value = input.trim()
  if (!value || /\s/.test(value)) return false
  try {
    const url = new URL(/^[a-z][a-z0-9+.-]*:\/\//i.test(value) ? value : `https://${value}`)
    return (url.protocol === 'http:' || url.protocol === 'https:') && url.hostname.includes('.')
  } catch {
    return false
  }
}

/** Extract the filename from a Content-Disposition header (supports RFC 5987 `filename*`). */
export function filenameFromContentDisposition(header: string | null, fallback = 'download'): string {
  if (!header) return fallback
  const star = /filename\*\s*=\s*([^']*)''([^;]+)/i.exec(header)
  if (star) {
    try {
      return sanitizeFilename(decodeURIComponent(star[2].trim()), fallback)
    } catch {
      // fall through to the plain filename parameter
    }
  }
  const plain = /filename\s*=\s*"?([^";]+)"?/i.exec(header)
  return plain ? sanitizeFilename(plain[1].trim(), fallback) : fallback
}

function sanitizeFilename(name: string, fallback: string): string {
  // oxlint-disable-next-line no-control-regex -- control characters are stripped on purpose
  const cleaned = name.replace(/[\\/:*?"<>|\u0000-\u001f]/g, '_').trim()
  return cleaned || fallback
}

export const PLATFORM_NAMES: Record<Platform, string> = {
  youtube: 'YouTube',
  instagram: 'Instagram',
}

export const downloadKey = (itemIndex: number, optionId: string) => `${itemIndex}:${optionId}`
