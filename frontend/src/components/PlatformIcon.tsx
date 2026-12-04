import type { Platform } from '../types'
import { PLATFORM_NAMES } from '../utils/format'
import { InstagramIcon, LinkIcon, YouTubeIcon } from './Icons'

interface Props {
  platform: Platform | null
  size?: number
}

export function PlatformIcon({ platform, size = 22 }: Props) {
  const label = platform ? PLATFORM_NAMES[platform] : 'Link'
  return (
    <span className="platform-icon" role="img" aria-label={label} title={label}>
      {platform === 'youtube' && <YouTubeIcon size={size} />}
      {platform === 'instagram' && <InstagramIcon size={size} />}
      {platform === null && <LinkIcon size={size} />}
    </span>
  )
}
