import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import { UrlForm } from './UrlForm'

describe('UrlForm', () => {
  it('submits a trimmed supported url', async () => {
    const onSubmit = vi.fn()
    render(<UrlForm loading={false} onSubmit={onSubmit} />)
    await userEvent.type(screen.getByLabelText(/instagram or youtube url/i), '  https://youtu.be/dQw4w9WgXcQ ')
    expect(screen.getByRole('img', { name: 'YouTube' })).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: /get media/i }))
    expect(onSubmit).toHaveBeenCalledWith('https://youtu.be/dQw4w9WgXcQ')
  })

  it('shows the instagram icon for instagram links', async () => {
    render(<UrlForm loading={false} onSubmit={vi.fn()} />)
    await userEvent.type(screen.getByLabelText(/instagram or youtube url/i), 'https://www.instagram.com/reel/abc123/')
    expect(screen.getByRole('img', { name: 'Instagram' })).toBeInTheDocument()
  })

  it('rejects unsupported platforms with a message', async () => {
    const onSubmit = vi.fn()
    render(<UrlForm loading={false} onSubmit={onSubmit} />)
    await userEvent.type(screen.getByLabelText(/instagram or youtube url/i), 'https://example.com/video')
    await userEvent.click(screen.getByRole('button', { name: /get media/i }))
    expect(onSubmit).not.toHaveBeenCalled()
    expect(screen.getByText(/only instagram and youtube links are supported/i)).toBeInTheDocument()
  })

  it('rejects invalid input', async () => {
    const onSubmit = vi.fn()
    render(<UrlForm loading={false} onSubmit={onSubmit} />)
    await userEvent.type(screen.getByLabelText(/instagram or youtube url/i), 'hello world')
    await userEvent.click(screen.getByRole('button', { name: /get media/i }))
    expect(onSubmit).not.toHaveBeenCalled()
    expect(screen.getByText(/does not look like a valid link/i)).toBeInTheDocument()
  })

  it('disables input while loading', () => {
    render(<UrlForm loading onSubmit={vi.fn()} />)
    expect(screen.getByLabelText(/instagram or youtube url/i)).toBeDisabled()
    expect(screen.getByRole('status', { name: /fetching media/i })).toBeInTheDocument()
  })
})
