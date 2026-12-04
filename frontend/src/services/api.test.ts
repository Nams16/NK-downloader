import { afterEach, describe, expect, it, vi } from 'vitest'
import { jsonResponse, youtubeInfo } from '../test/fixtures'
import { ApiError, downloadMedia, downloadUrl, fetchMediaInfo, thumbnailUrl } from './api'

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('fetchMediaInfo', () => {
  it('posts the url and unwraps the envelope', async () => {
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse({ success: true, data: youtubeInfo, error: null }))
    vi.stubGlobal('fetch', fetchMock)

    const info = await fetchMediaInfo('https://youtu.be/dQw4w9WgXcQ')

    expect(info.title).toBe('Sample video')
    const [url, init] = fetchMock.mock.calls[0]
    expect(url).toBe('/api/v1/info')
    expect(init.method).toBe('POST')
    expect(JSON.parse(init.body)).toEqual({ url: 'https://youtu.be/dQw4w9WgXcQ' })
  })

  it('throws ApiError with the server message', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(
        jsonResponse(
          { success: false, data: null, error: { code: 'ACCESS_RESTRICTED', message: 'Private media' } },
          403,
        ),
      ),
    )
    await expect(fetchMediaInfo('x')).rejects.toMatchObject({
      name: 'ApiError',
      code: 'ACCESS_RESTRICTED',
      status: 403,
      message: 'Private media',
    })
  })

  it('maps network failures to a friendly error', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('Failed to fetch')))
    const error = await fetchMediaInfo('x').catch((e) => e)
    expect(error).toBeInstanceOf(ApiError)
    expect(error.code).toBe('NETWORK_ERROR')
  })

  it('handles non-JSON error pages', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response('<html>Bad gateway</html>', { status: 502 })))
    await expect(fetchMediaInfo('x')).rejects.toMatchObject({ code: 'HTTP_ERROR', status: 502 })
  })
})

describe('downloadMedia', () => {
  it('reports progress and returns the file', async () => {
    const chunks = [new Uint8Array([1, 2, 3]), new Uint8Array([4, 5])]
    const stream = new ReadableStream<Uint8Array>({
      start(controller) {
        chunks.forEach((c) => controller.enqueue(c))
        controller.close()
      },
    })
    const fetchMock = vi.fn().mockResolvedValue(
      new Response(stream, {
        status: 200,
        headers: {
          'Content-Length': '5',
          'Content-Disposition': "attachment; filename*=utf-8''clip%20one.mp4",
        },
      }),
    )
    vi.stubGlobal('fetch', fetchMock)
    const onStart = vi.fn()
    const onProgress = vi.fn()

    const file = await downloadMedia(youtubeInfo.url, 0, 'v:137', { onStart, onProgress })

    expect(fetchMock.mock.calls[0][0]).toBe(downloadUrl(youtubeInfo.url, 0, 'v:137'))
    expect(onStart).toHaveBeenCalledWith(5)
    expect(onProgress).toHaveBeenNthCalledWith(1, 3, 5)
    expect(onProgress).toHaveBeenLastCalledWith(5, 5)
    expect(file.filename).toBe('clip one.mp4')
    expect(file.blob.size).toBe(5)
  })

  it('throws on error responses', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(
        jsonResponse({ success: false, data: null, error: { code: 'FILE_TOO_LARGE', message: 'Too big' } }, 413),
      ),
    )
    await expect(downloadMedia('u', 0, 'p:18')).rejects.toMatchObject({ code: 'FILE_TOO_LARGE' })
  })
})

describe('url helpers', () => {
  it('builds encoded urls', () => {
    expect(downloadUrl('https://youtu.be/x?a=1', 2, 'v:137')).toBe(
      '/api/v1/download?url=https%3A%2F%2Fyoutu.be%2Fx%3Fa%3D1&item=2&option=v%3A137',
    )
    expect(thumbnailUrl('https://i.ytimg.com/a.jpg')).toBe('/api/v1/thumbnail?url=https%3A%2F%2Fi.ytimg.com%2Fa.jpg')
    expect(thumbnailUrl(null)).toBeUndefined()
  })
})
