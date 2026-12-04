import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import App from './App'
import { jsonResponse, youtubeInfo } from './test/fixtures'

const health = {
  success: true,
  data: { status: 'ok', version: '1.0.0', ffmpeg_available: true, supported_platforms: ['youtube', 'instagram'], max_filesize_mb: 500 },
  error: null,
}

function mockFetch(handler: (url: string, init?: RequestInit) => Response | Promise<Response>) {
  const fn = vi.fn((input: RequestInfo | URL, init?: RequestInit) => Promise.resolve(handler(String(input), init)))
  vi.stubGlobal('fetch', fn)
  return fn
}

beforeEach(() => {
  window.localStorage.clear()
  URL.createObjectURL = vi.fn(() => 'blob:mock')
  URL.revokeObjectURL = vi.fn()
})

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('App', () => {
  it('fetches media info and downloads a format', async () => {
    const click = vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => {})
    mockFetch((url) => {
      if (url.endsWith('/health')) return jsonResponse(health)
      if (url.endsWith('/info')) return jsonResponse({ success: true, data: youtubeInfo, error: null })
      if (url.includes('/download'))
        return new Response('abc', {
          headers: { 'Content-Length': '3', 'Content-Disposition': 'attachment; filename="clip.mp4"' },
        })
      return new Response('', { status: 404 })
    })

    render(<App />)
    await userEvent.type(screen.getByLabelText(/instagram or youtube url/i), 'https://youtu.be/dQw4w9WgXcQ')
    await userEvent.click(screen.getByRole('button', { name: /get media/i }))

    expect(await screen.findByRole('heading', { name: 'Sample video' })).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Download 1080p · MP4' }))

    expect(await screen.findByText(/download complete/i)).toBeInTheDocument()
    expect(screen.getByText(/clip\.mp4/)).toBeInTheDocument()
    expect(click).toHaveBeenCalled()
  })

  it('shows API errors', async () => {
    mockFetch((url) => {
      if (url.endsWith('/health')) return jsonResponse(health)
      return jsonResponse(
        {
          success: false,
          data: null,
          error: { code: 'ACCESS_RESTRICTED', message: 'Only publicly accessible media can be downloaded.' },
        },
        403,
      )
    })

    render(<App />)
    await userEvent.type(screen.getByLabelText(/instagram or youtube url/i), 'https://www.instagram.com/p/Cabc123/')
    await userEvent.click(screen.getByRole('button', { name: /get media/i }))

    const alert = await screen.findByRole('alert')
    expect(alert).toHaveTextContent(/could not fetch media/i)
    expect(alert).toHaveTextContent(/only publicly accessible media/i)
  })

  it('toggles dark mode and persists it', async () => {
    mockFetch(() => jsonResponse(health))
    render(<App />)
    const initial = document.documentElement.dataset.theme
    await userEvent.click(screen.getByRole('button', { name: /switch to (dark|light) mode/i }))
    await waitFor(() => expect(document.documentElement.dataset.theme).not.toBe(initial))
    expect(window.localStorage.getItem('nkd-theme')).toBe(document.documentElement.dataset.theme)
  })
})
