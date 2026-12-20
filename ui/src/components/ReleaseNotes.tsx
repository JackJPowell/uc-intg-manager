import Markdown from 'react-markdown'
import remarkGfm from 'remark-gfm'

export function ReleaseNotes({ notes }: { notes?: string | null }) {
  return <div className="release-notes-content">
    <Markdown remarkPlugins={[remarkGfm]} components={{
      a: ({ children, href, title }) => <a href={href} title={title} target="_blank" rel="noreferrer">{children}</a>,
      img: ({ src, alt, title }) => src ? <img src={src} alt={alt} title={title} loading="lazy" /> : null,
    }}>{notes?.trim() ? notes : 'No release notes were provided for this version.'}</Markdown>
  </div>
}
