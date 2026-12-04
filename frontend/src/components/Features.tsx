import { InstagramIcon, MusicIcon, YouTubeIcon } from './Icons'

const FEATURES = [
  {
    icon: <YouTubeIcon size={28} />,
    title: 'YouTube videos',
    text: 'Choose from every available resolution — from 144p up to 4K when offered.',
  },
  {
    icon: <InstagramIcon size={28} />,
    title: 'Instagram reels & posts',
    text: 'Save public reels, videos and carousel posts in their original quality.',
  },
  {
    icon: <MusicIcon size={28} />,
    title: 'Audio only',
    text: 'Grab just the soundtrack in M4A, WebM or MP3 where permitted.',
  },
]

export function Features() {
  return (
    <section className="features" aria-label="Features">
      {FEATURES.map((f) => (
        <div className="feature" key={f.title}>
          <div className="feature-icon">{f.icon}</div>
          <h3>{f.title}</h3>
          <p className="muted">{f.text}</p>
        </div>
      ))}
    </section>
  )
}
