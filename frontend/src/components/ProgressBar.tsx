interface Props {
  /** 0..1, or null for an indeterminate bar. */
  value: number | null
  label: string
}

export function ProgressBar({ value, label }: Props) {
  const percent = value == null ? undefined : Math.round(Math.min(Math.max(value, 0), 1) * 100)
  return (
    <div
      className={`progress ${percent === undefined ? 'indeterminate' : ''}`}
      role="progressbar"
      aria-label={label}
      aria-valuemin={0}
      aria-valuemax={100}
      aria-valuenow={percent}
    >
      <div className="progress-fill" style={percent === undefined ? undefined : { width: `${percent}%` }} />
    </div>
  )
}
