import React from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import { ReleaseNotes } from './ReleaseNotes'

const render = (notes?: string | null) => renderToStaticMarkup(<ReleaseNotes notes={notes} />)

describe('release notes Markdown', () => {
  it('renders headings, lists, emphasis, code, and external links', () => {
    const html = render('## Changes\n\n- **Fixed** a bug\n- Use `setup`\n\n```sh\necho ready\n```\n\n[Details](https://github.com/owner/repo)')
    expect(html).toContain('<h2>Changes</h2>')
    expect(html).toContain('<li><strong>Fixed</strong> a bug</li>')
    expect(html).toContain('<code>setup</code>')
    expect(html).toContain('<pre><code class="language-sh">echo ready\n</code></pre>')
    expect(html).toContain('href="https://github.com/owner/repo" target="_blank" rel="noreferrer"')
  })

  it('supports GitHub tables, task lists, strikethrough, and autolinks', () => {
    const html = render('| Change | Status |\n| --- | --- |\n| Fix | Done |\n\n- [x] Shipped\n\n~~Old~~\n\nhttps://github.com')
    expect(html).toContain('<table>')
    expect(html).toContain('<th>Change</th>')
    expect(html).toContain('type="checkbox" disabled="" checked=""')
    expect(html).toContain('<del>Old</del>')
    expect(html).toContain('href="https://github.com"')
  })

  it('escapes embedded HTML and blocks unsafe link and image URLs', () => {
    const html = render('<script>alert(1)</script>\n\n<img src=x onerror=alert(1)>\n\n[Click](javascript:alert%281%29)\n\n![Image](javascript:alert%281%29)')
    expect(html).not.toContain('<script>')
    expect(html).not.toContain('<img src="x"')
    expect(html).not.toContain('javascript:')
    expect(html).not.toContain('<img')
    expect(html).toContain('&lt;script&gt;')
  })

  it.each([undefined, null, '', '   \n'])('shows a fallback for empty notes: %j', notes => {
    expect(render(notes)).toContain('<p>No release notes were provided for this version.</p>')
  })
})
