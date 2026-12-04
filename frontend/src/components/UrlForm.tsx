import { useState, type FormEvent } from 'react'
import { detectPlatform, isProbablyUrl } from '../utils/format'
import { PlatformIcon } from './PlatformIcon'
import { Spinner } from './Spinner'

interface Props {
  loading: boolean
  onSubmit: (url: string) => void
}

export function UrlForm({ loading, onSubmit }: Props) {
  const [value, setValue] = useState('')
  const [touched, setTouched] = useState(false)
  const platform = detectPlatform(value)

  let validation: string | null = null
  if (touched && value.trim()) {
    if (!isProbablyUrl(value)) validation = 'That does not look like a valid link.'
    else if (!platform) validation = 'Only Instagram and YouTube links are supported.'
  }

  const handleSubmit = (event: FormEvent) => {
    event.preventDefault()
    setTouched(true)
    const url = value.trim()
    if (!url || !isProbablyUrl(url) || !detectPlatform(url)) return
    onSubmit(url)
  }

  const handlePaste = async () => {
    try {
      const text = await navigator.clipboard.readText()
      if (text) {
        setValue(text.trim())
        setTouched(true)
      }
    } catch {
      // Clipboard permission denied – the user can paste manually.
    }
  }

  const canPaste = typeof navigator !== 'undefined' && !!navigator.clipboard?.readText

  return (
    <form className="url-form" onSubmit={handleSubmit} noValidate>
      <label htmlFor="media-url" className="sr-only">
        Instagram or YouTube URL
      </label>
      <div className={`url-input-wrap ${validation ? 'invalid' : ''}`}>
        <PlatformIcon platform={platform} />
        <input
          id="media-url"
          type="url"
          inputMode="url"
          autoComplete="off"
          spellCheck={false}
          placeholder="Paste an Instagram or YouTube link…"
          value={value}
          onChange={(e) => setValue(e.target.value)}
          onBlur={() => setTouched(true)}
          aria-invalid={validation ? true : undefined}
          aria-describedby={validation ? 'url-error' : undefined}
          disabled={loading}
        />
        {canPaste && !value && (
          <button type="button" className="ghost-button" onClick={handlePaste} disabled={loading}>
            Paste
          </button>
        )}
        <button type="submit" className="primary-button" disabled={loading || !value.trim()}>
          {loading ? (
            <>
              <Spinner label="Fetching media" /> Fetching…
            </>
          ) : (
            'Get media'
          )}
        </button>
      </div>
      {validation && (
        <p id="url-error" className="field-error">
          {validation}
        </p>
      )}
    </form>
  )
}
