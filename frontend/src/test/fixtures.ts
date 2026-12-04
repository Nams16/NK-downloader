import type { MediaInfo } from '../types'

export const youtubeInfo: MediaInfo = {
  platform: 'youtube',
  content_type: 'video',
  media_id: 'dQw4w9WgXcQ',
  url: 'https://www.youtube.com/watch?v=dQw4w9WgXcQ',
  title: 'Sample video',
  uploader: 'Sample channel',
  thumbnail: 'https://i.ytimg.com/vi/dQw4w9WgXcQ/maxresdefault.jpg',
  duration: 212,
  is_carousel: false,
  items: [
    {
      index: 0,
      title: 'Sample video',
      thumbnail: 'https://i.ytimg.com/vi/dQw4w9WgXcQ/maxresdefault.jpg',
      duration: 212,
      options: [
        {
          id: 'v:137',
          kind: 'video',
          label: '1080p · MP4',
          ext: 'mp4',
          quality: '1080p',
          height: 1080,
          fps: 25,
          bitrate_kbps: 4000,
          filesize: 83_400_000,
          filesize_approximate: false,
          has_audio: true,
          note: 'Video merged with best audio',
        },
        {
          id: 'a:140',
          kind: 'audio',
          label: 'Audio · M4A',
          ext: 'm4a',
          quality: '130 kbps',
          height: null,
          fps: null,
          bitrate_kbps: 129.5,
          filesize: 3_400_000,
          filesize_approximate: true,
          has_audio: true,
          note: null,
        },
      ],
    },
  ],
}

export const carouselInfo: MediaInfo = {
  ...youtubeInfo,
  platform: 'instagram',
  content_type: 'post',
  url: 'https://www.instagram.com/p/Cabc123/',
  is_carousel: true,
  duration: null,
  items: [
    { ...youtubeInfo.items[0], index: 0, title: 'Item 1', options: [{ ...youtubeInfo.items[0].options[0], id: 'p:1', quality: '1350p' }] },
    { ...youtubeInfo.items[0], index: 1, title: 'Item 2', options: [{ ...youtubeInfo.items[0].options[0], id: 'p:2', quality: '1280p' }] },
  ],
}

export function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } })
}
