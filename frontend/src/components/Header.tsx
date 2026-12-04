import type { Theme } from '../hooks/useTheme'
import { DownloadIcon } from './Icons'
import { ThemeToggle } from './ThemeToggle'

interface Props {
  theme: Theme
  onToggleTheme: () => void
}

export function Header({ theme, onToggleTheme }: Props) {
  return (
    <header className="header">
      <div className="container header-inner">
        <a className="brand" href="/" aria-label="NK Downloader home">
          <span className="brand-mark">
            <DownloadIcon size={18} />
          </span>
          <span className="brand-name">
            NK <span className="muted">Downloader</span>
          </span>
        </a>
        <ThemeToggle theme={theme} onToggle={onToggleTheme} />
      </div>
    </header>
  )
}
