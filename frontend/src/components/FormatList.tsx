import type { DownloadState, FormatOption } from '../types'
import { downloadKey, formatBytes } from '../utils/format'
import { DownloadIcon, MusicIcon, VideoIcon } from './Icons'
import { ProgressBar } from './ProgressBar'
import { Spinner } from './Spinner'

interface Props {
  itemIndex: number
  options: FormatOption[]
  download: DownloadState | null
  onDownload: (itemIndex: number, option: FormatOption) => void
}

function OptionRow({
  option,
  state,
  disabled,
  onClick,
}: {
  option: FormatOption
  state: DownloadState | null
  disabled: boolean
  onClick: () => void
}) {
  const size = option.filesize ? `${option.filesize_approximate ? '~' : ''}${formatBytes(option.filesize)}` : null
  const busy = state?.phase === 'preparing' || state?.phase === 'downloading'
  return (
    <li className="format-row">
      <span className={`format-kind ${option.kind}`}>
        {option.kind === 'video' ? <VideoIcon size={16} /> : <MusicIcon size={16} />}
      </span>
      <div className="format-meta">
        <span className="format-quality">{option.quality}</span>
        <span className="format-details">
          <span className="badge">{option.ext.toUpperCase()}</span>
          {size && <span>{size}</span>}
          {option.note && <span className="muted">{option.note}</span>}
        </span>
        {busy && state && (
          <div className="format-progress">
            <ProgressBar
              value={state.phase === 'downloading' ? state.progress : null}
              label={`Downloading ${option.label}`}
            />
            <span className="progress-text">
              {state.phase === 'preparing'
                ? 'Preparing file on server…'
                : state.progress != null
                  ? `${Math.round(state.progress * 100)}% · ${formatBytes(state.receivedBytes)}`
                  : formatBytes(state.receivedBytes)}
            </span>
          </div>
        )}
      </div>
      <button
        type="button"
        className="download-button"
        onClick={onClick}
        disabled={disabled}
        aria-label={`Download ${option.label}`}
      >
        {busy ? <Spinner label="Downloading" /> : <DownloadIcon size={18} />}
        <span className="download-button-text">{busy ? 'Working' : 'Download'}</span>
      </button>
    </li>
  )
}

export function FormatList({ itemIndex, options, download, onDownload }: Props) {
  const video = options.filter((o) => o.kind === 'video')
  const audio = options.filter((o) => o.kind === 'audio')
  const anyBusy = download?.phase === 'preparing' || download?.phase === 'downloading'

  const renderGroup = (title: string, group: FormatOption[]) =>
    group.length > 0 && (
      <section className="format-group" aria-label={title}>
        <h4>{title}</h4>
        <ul>
          {group.map((option) => {
            const key = downloadKey(itemIndex, option.id)
            return (
              <OptionRow
                key={option.id}
                option={option}
                state={download?.key === key ? download : null}
                disabled={anyBusy}
                onClick={() => onDownload(itemIndex, option)}
              />
            )
          })}
        </ul>
      </section>
    )

  return (
    <div className="format-list">
      {renderGroup('Video', video)}
      {renderGroup('Audio only', audio)}
    </div>
  )
}
