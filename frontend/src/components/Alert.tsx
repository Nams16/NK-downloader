import type { ReactNode } from 'react'
import { AlertIcon, CheckIcon, CloseIcon } from './Icons'

interface Props {
  variant: 'error' | 'success' | 'info'
  title?: string
  children: ReactNode
  onDismiss?: () => void
}

export function Alert({ variant, title, children, onDismiss }: Props) {
  return (
    <div className={`alert alert-${variant}`} role={variant === 'error' ? 'alert' : 'status'}>
      <span className="alert-icon">{variant === 'success' ? <CheckIcon /> : <AlertIcon />}</span>
      <div className="alert-body">
        {title && <strong className="alert-title">{title}</strong>}
        <div>{children}</div>
      </div>
      {onDismiss && (
        <button type="button" className="icon-button small" onClick={onDismiss} aria-label="Dismiss message">
          <CloseIcon size={16} />
        </button>
      )}
    </div>
  )
}
