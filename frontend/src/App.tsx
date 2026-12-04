import { useCallback, useEffect, useRef, useState } from 'react'
import { Alert } from './components/Alert'
import { Features } from './components/Features'
import { Footer } from './components/Footer'
import { Header } from './components/Header'
import { MediaCard } from './components/MediaCard'
import { UrlForm } from './components/UrlForm'
import { useTheme } from './hooks/useTheme'
import { ApiError, downloadMedia, fetchHealth, fetchMediaInfo, saveBlob } from './services/api'
import type { DownloadState, FormatOption, HealthInfo, MediaInfo } from './types'
import { downloadKey } from './utils/format'

type Message = { variant: 'error' | 'success'; title: string; text: string }

function errorMessage(error: unknown): string {
  if (error instanceof ApiError) return error.message
  return 'Something went wrong. Please try again.'
}

export default function App() {
  const { theme, toggleTheme } = useTheme()
  const [loading, setLoading] = useState(false)
  const [info, setInfo] = useState<MediaInfo | null>(null)
  const [message, setMessage] = useState<Message | null>(null)
  const [download, setDownload] = useState<DownloadState | null>(null)
  const [health, setHealth] = useState<HealthInfo | null>(null)
  const infoController = useRef<AbortController | null>(null)

  useEffect(() => {
    const controller = new AbortController()
    fetchHealth(controller.signal)
      .then(setHealth)
      .catch(() => setHealth(null))
    return () => controller.abort()
  }, [])

  const handleSubmit = useCallback(async (url: string) => {
    infoController.current?.abort()
    const controller = new AbortController()
    infoController.current = controller
    setLoading(true)
    setMessage(null)
    setInfo(null)
    setDownload(null)
    try {
      const result = await fetchMediaInfo(url, controller.signal)
      setInfo(result)
    } catch (error) {
      if ((error as Error).name === 'AbortError') return
      setMessage({ variant: 'error', title: 'Could not fetch media', text: errorMessage(error) })
    } finally {
      if (infoController.current === controller) setLoading(false)
    }
  }, [])

  const handleDownload = useCallback(
    async (itemIndex: number, option: FormatOption) => {
      if (!info) return
      const key = downloadKey(itemIndex, option.id)
      setMessage(null)
      setDownload({ key, phase: 'preparing', progress: null, receivedBytes: 0 })
      try {
        const file = await downloadMedia(info.url, itemIndex, option.id, {
          onStart: (total) =>
            setDownload({ key, phase: 'downloading', progress: total ? 0 : null, receivedBytes: 0 }),
          onProgress: (received, total) =>
            setDownload({
              key,
              phase: 'downloading',
              progress: total ? received / total : null,
              receivedBytes: received,
            }),
        })
        saveBlob(file.blob, file.filename)
        setDownload({ key, phase: 'done', progress: 1, receivedBytes: file.blob.size })
        setMessage({ variant: 'success', title: 'Download complete', text: `Saved “${file.filename}”.` })
      } catch (error) {
        setDownload({ key, phase: 'error', progress: null, receivedBytes: 0 })
        setMessage({ variant: 'error', title: 'Download failed', text: errorMessage(error) })
      }
    },
    [info],
  )

  return (
    <div className="app">
      <Header theme={theme} onToggleTheme={toggleTheme} />
      <main className="container main">
        <section className="hero">
          <h1>
            Download <span className="gradient-text">Instagram</span> &amp;{' '}
            <span className="gradient-text">YouTube</span> media
          </h1>
          <p className="hero-subtitle muted">
            Paste a link to a public video, reel or post, pick a format, and save it — fast and free.
          </p>
          <UrlForm loading={loading} onSubmit={handleSubmit} />
        </section>

        <div className="messages" aria-live="polite">
          {message && (
            <Alert variant={message.variant} title={message.title} onDismiss={() => setMessage(null)}>
              {message.text}
            </Alert>
          )}
          {info && health && !health.ffmpeg_available && info.platform === 'youtube' && (
            <Alert variant="info">
              Higher resolutions and MP3 conversion are unavailable because FFmpeg is not installed on the server.
            </Alert>
          )}
        </div>

        {loading && (
          <div className="media-card skeleton" aria-hidden>
            <div className="thumbnail placeholder" />
            <div className="media-body">
              <div className="skeleton-line wide" />
              <div className="skeleton-line" />
              <div className="skeleton-line" />
            </div>
          </div>
        )}

        {info && <MediaCard key={info.url} info={info} download={download} onDownload={handleDownload} />}

        {!info && !loading && <Features />}
      </main>
      <Footer />
    </div>
  )
}
