import type { Integration } from './models'

export function canBulkUpdate(item: Integration): boolean {
  return item.updateAvailable && item.management === 'custom' && item.capabilities.update && !item.capabilities.selfUpdate && item.inplaceUpgradeAvailable === true
}
