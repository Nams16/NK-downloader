import { useState } from 'react'
import { thumbnailUrl } from '../services/api'
import type { DownloadState, FormatOption, MediaInfo } from '../types'
import { formatDuration, PLATFORM_NAMES } from '../utils/format'
import { FormatList } from './FormatList'
import { ClockIcon } from './Icons'
import { PlatformIcon } from './PlatformIcon'

interface Props {
  info: MediaInfo
  download: DownloadState | null
  onDownload: (itemIndex: number, option: FormatOption) => void
}

function Thumbnail({ src, alt }: { src: string | null; alt: string }) {
  const [failed, setFailed] = useState(false)
  const proxied = thumbnailUrl(src)
  if (!proxied || failed) return <div className="thumbnail placeholder" aria-hidden />
  return (
    <img
      className="thumbnail"
      src={proxied}
      alt={alt}
      loading="lazy"
      referrerPolicy="no-referrer"
      onError={() => setFailed(true)}
    />
  )
}

export function MediaCard({ info, download, onDownload }: Props) {
  const [selected, setSelected] = useState(0)
  const item = info.items[Math.min(selected, info.items.length - 1)]
  const duration = formatDuration(item?.duration ?? info.duration)

  return (
    <article className="media-card" aria-label="Media details">
      <div className="media-preview">
        <Thumbnail src={item?.thumbnail ?? info.thumbnail} alt={`Thumbnail for ${info.title}`} />
        {duration && (
          <span className="duration-chip">
            <ClockIcon size={14} /> {duration}
          </span>
        )}
      </div>
      <div className="media-body">
        <div className="media-platform">
          <PlatformIcon platform={info.platform} size={18} />
          <span>
            {PLATFORM_NAMES[info.platform]} · {info.content_type}
          </span>
        </div>
        <h2 className="media-title" title={info.title}>
          {info.title}
        </h2>
        {info.uploader && <p className="muted media-uploader">by {info.uploader}</p>}

        {info.items.length > 1 && (
          <div className="carousel-tabs" role="tablist" aria-label="Carousel items">
            {info.items.map((entry, i) => (
              <button
                key={entry.index}
                type="button"
                role="tab"
                aria-selected={i === selected}
                className={`carousel-tab ${i === selected ? 'active' : ''}`}
                onClick={() => setSelected(i)}
              >
                {i + 1}
              </button>
            ))}
          </div>
        )}

        {item && (
          <FormatList itemIndex={item.index} options={item.options} download={download} onDownload={onDownload} />
        )}
      </div>
    </article>
  )
}
