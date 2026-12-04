import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import { carouselInfo, youtubeInfo } from '../test/fixtures'
import { MediaCard } from './MediaCard'

describe('MediaCard', () => {
  it('shows metadata and grouped formats', () => {
    render(<MediaCard info={youtubeInfo} download={null} onDownload={vi.fn()} />)
    expect(screen.getByRole('heading', { name: 'Sample video' })).toBeInTheDocument()
    expect(screen.getByText('by Sample channel')).toBeInTheDocument()
    expect(screen.getByText('3:32')).toBeInTheDocument()
    expect(screen.getByRole('img', { name: /thumbnail for sample video/i })).toHaveAttribute(
      'src',
      '/api/v1/thumbnail?url=https%3A%2F%2Fi.ytimg.com%2Fvi%2FdQw4w9WgXcQ%2Fmaxresdefault.jpg',
    )
    expect(screen.getByRole('region', { name: 'Video' })).toHaveTextContent('1080p')
    expect(screen.getByRole('region', { name: 'Audio only' })).toHaveTextContent('~3.2 MB')
  })

  it('calls onDownload with the selected option', async () => {
    const onDownload = vi.fn()
    render(<MediaCard info={youtubeInfo} download={null} onDownload={onDownload} />)
    await userEvent.click(screen.getByRole('button', { name: 'Download Audio · M4A' }))
    expect(onDownload).toHaveBeenCalledWith(0, youtubeInfo.items[0].options[1])
  })

  it('shows progress and disables buttons while downloading', () => {
    render(
      <MediaCard
        info={youtubeInfo}
        download={{ key: '0:v:137', phase: 'downloading', progress: 0.42, receivedBytes: 1024 * 1024 }}
        onDownload={vi.fn()}
      />,
    )
    expect(screen.getByRole('progressbar')).toHaveAttribute('aria-valuenow', '42')
    expect(screen.getByText(/42% · 1.0 MB/)).toBeInTheDocument()
    screen.getAllByRole('button', { name: /^download/i }).forEach((b) => expect(b).toBeDisabled())
  })

  it('shows an indeterminate bar while preparing', () => {
    render(
      <MediaCard
        info={youtubeInfo}
        download={{ key: '0:a:140', phase: 'preparing', progress: null, receivedBytes: 0 }}
        onDownload={vi.fn()}
      />,
    )
    expect(screen.getByRole('progressbar')).not.toHaveAttribute('aria-valuenow')
    expect(screen.getByText(/preparing file on server/i)).toBeInTheDocument()
  })

  it('lets the user switch between carousel items', async () => {
    const onDownload = vi.fn()
    render(<MediaCard info={carouselInfo} download={null} onDownload={onDownload} />)
    expect(screen.getByText('1350p')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('tab', { name: '2' }))
    expect(screen.getByText('1280p')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: /^download/i }))
    expect(onDownload).toHaveBeenCalledWith(1, carouselInfo.items[1].options[0])
  })
})
