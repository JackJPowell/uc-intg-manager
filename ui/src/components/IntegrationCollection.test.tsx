import React from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { describe, expect, it, vi } from 'vitest'
import type { Integration } from '../lib/models'
import { IntegrationCollection } from './IntegrationCollection'

vi.mock('@tanstack/react-router', () => ({ Link: ({ children }: React.PropsWithChildren) => <a>{children}</a> }))
vi.mock('./IntegrationCard', () => ({ IntegrationCard: ({ item }: { item: Integration }) => <article>{item.name}</article> }))

function renderCollection(overrides: Partial<Integration>[] = [], mode: 'installed' | 'catalog' = 'installed') {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false, staleTime: Infinity } } })
  const items = overrides.map((item, index) => ({
    id: `driver-${index}`, name: `Integration ${index}`, description: '', categories: [],
    repository: { stars: 0, downloads: 0 }, management: 'custom', updateAvailable: true,
    capabilities: { update: true, selfUpdate: false }, inplaceUpgradeAvailable: true,
    originalIndex: index, ...item,
  }))
  client.setQueryData([mode, 'integrations'], items)
  const html = renderToStaticMarkup(<QueryClientProvider client={client}><IntegrationCollection mode={mode} /></QueryClientProvider>)
  client.clear()
  return html
}

describe('Update All availability', () => {
  it('offers Update All beside Refresh when at least one integration can be updated', () => {
    const html = renderCollection([{}, { management: 'external' }])
    expect(html).toContain('Update All</button>')
    expect(html).toContain('Refresh</button>')
    expect(html.indexOf('Update All</button>')).toBeLessThan(html.indexOf('Refresh</button>'))
  })

  it.each<Partial<Integration>>([
    { updateAvailable: false },
    { management: 'external' },
    { management: 'official' },
    { management: 'self_managed' },
    { inplaceUpgradeAvailable: false },
    { inplaceUpgradeAvailable: null },
    { capabilities: { update: false } as Integration['capabilities'] },
  ])('hides Update All for ineligible updates: %j', item => {
    expect(renderCollection([item])).not.toContain('Update All</button>')
  })

  it('hides Update All in the catalog and when no integrations are installed', () => {
    expect(renderCollection([{}], 'catalog')).not.toContain('Update All</button>')
    expect(renderCollection()).not.toContain('Update All</button>')
  })
})
