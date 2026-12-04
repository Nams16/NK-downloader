import { describe, expect, it } from 'vitest'
import { detectPlatform, filenameFromContentDisposition, formatBytes, formatDuration, isProbablyUrl } from './format'

describe('formatDuration', () => {
  it.each([
    [0, '0:00'],
    [9, '0:09'],
    [212, '3:32'],
    [3725, '1:02:05'],
    [59.6, '1:00'],
  ])('formats %s seconds as %s', (input, expected) => {
    expect(formatDuration(input)).toBe(expected)
  })

  it('returns an empty string for missing values', () => {
    expect(formatDuration(null)).toBe('')
    expect(formatDuration(undefined)).toBe('')
    expect(formatDuration(-1)).toBe('')
  })
})

describe('formatBytes', () => {
  it.each([
    [500, '500 B'],
    [1536, '1.5 KB'],
    [83_400_000, '79.5 MB'],
    [500 * 1024 * 1024, '500 MB'],
    [3 * 1024 ** 3, '3.0 GB'],
  ])('formats %s as %s', (input, expected) => {
    expect(formatBytes(input)).toBe(expected)
  })

  it('handles missing values', () => {
    expect(formatBytes(null)).toBe('')
  })
})

describe('detectPlatform', () => {
  it.each([
    ['https://www.youtube.com/watch?v=dQw4w9WgXcQ', 'youtube'],
    ['youtu.be/dQw4w9WgXcQ', 'youtube'],
    ['https://m.youtube.com/shorts/dQw4w9WgXcQ', 'youtube'],
    ['https://www.instagram.com/reel/C1a2B3c4D5e/', 'instagram'],
    ['instagram.com/p/abc', 'instagram'],
    ['https://youtube.com.evil.com/watch?v=x', null],
    ['https://example.com', null],
    ['', null],
    ['not a url', null],
  ])('detects %s as %s', (input, expected) => {
    expect(detectPlatform(input)).toBe(expected)
  })
})

describe('isProbablyUrl', () => {
  it('accepts urls with or without scheme', () => {
    expect(isProbablyUrl('https://youtu.be/x')).toBe(true)
    expect(isProbablyUrl('youtu.be/x')).toBe(true)
  })

  it('rejects junk', () => {
    expect(isProbablyUrl('hello world')).toBe(false)
    expect(isProbablyUrl('javascript:alert(1)')).toBe(false)
    expect(isProbablyUrl('localhost')).toBe(false)
  })
})

describe('filenameFromContentDisposition', () => {
  it('prefers RFC 5987 encoded filenames', () => {
    expect(
      filenameFromContentDisposition("attachment; filename*=utf-8''Sample%20video%20%5Bx%5D.mp4"),
    ).toBe('Sample video [x].mp4')
  })

  it('falls back to the plain filename', () => {
    expect(filenameFromContentDisposition('attachment; filename="clip.mp4"')).toBe('clip.mp4')
  })

  it('strips path separators', () => {
    expect(filenameFromContentDisposition('attachment; filename="../../etc/passwd"')).toBe('.._.._etc_passwd')
  })

  it('uses the fallback when missing', () => {
    expect(filenameFromContentDisposition(null, 'x')).toBe('x')
  })
})
