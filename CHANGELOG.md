# Integration manager Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## v3.5.3

### Added

- Adopt Advanced Setup Flow

## v3.5.2

### Added

- **Rust SDK integration backups** — Support configuration backups for integrations built on the Unfolded Circle Rust SDK.

### Changed

- **Formatted release notes** — Integration release notes now display headings, lists, links, tables, and code blocks for easier reading.

## 3.5.0 - 2026-12-16

### Added

- **Update All** — Update all eligible integrations from Your integrations, excluding Docker and externally managed updates.
- **Stay awake during updates** — Prevent Remote standby during integration installs and updates.

### Changed

- **Clearer Remote update feedback** — Show “Updating…” with a spinner while an integration update is running.

### Fixed

- Suppress integration disconnect notifications while a Remote backup is running.
- Fix Docker startup failures caused by an outdated container Python path.

---

## 3.4.0 - 2026-12-01

### Added

- **Integration Manager webview entity** — Open the Remote-optimized manager directly from a profile page or activity, with native button defaults and device-state events. Docker installs can override its URL with `UC_INTG_MANAGER_WEBVIEW_URL`.
- **Status sensors** — Add “Updates available” and “Integrations with errors” counts for each configured Remote. Counts refresh through the existing background checks without opening the manager; error counts include disconnected integrations, and failed reads make the sensors unavailable.

### Changed

- Build device packages natively on Linux ARM64 with Python 3.14 and uv, using a glibc 2.35 baseline for glibc 2.38 devices.
- Share locked runtime, development, and packaging dependencies across CI, local development, and Docker images.
- Build Docker images concurrently with device packages while preserving multi-architecture images and stable-only `latest` tags.
- Update ucapi to 0.8.0, ucapi-framework to 1.10.0, and unfurled to 0.7.0 or later.

---

## 3.3.3 - 2026-11-17

### Fixed

- Corrects incorrectly reported unused number entities in the diagnosic reports

---

## 3.3.2 - 2026-11-17

### Fixed

- **Reconnect after standby** — Retry failed Remote connection tests with a delay that grows from 2 to 30 seconds, allowing Integration Manager to recover when Wi-Fi is not ready immediately after wake. Retries stop when the Remote enters standby or disconnects.

---

## v3.3.1 - 2026-11-14

### Fixed

- **Web server session cleanup** — Prevent HTTP sessions from surviving their event loop during shutdown, server failures, and restarts, which could cause "Event loop is closed" errors when loading installed integrations.

---

## v3.3.0 - 2026-11-09

### Added

- **Integration bundles** — View the integrations and versions inside installed bundles, check for updates, and rebuild and install updated bundles through bundle.unfolded.tools while preserving configuration and entities. Thanks @jstnjx! #57
- **Bundled integration badges** — Integration catalog cards now identify which installed bundle contains an integration.

---

## v3.2.2 - 2026-10-10

### Changed

- **Lower memory use during installs and updates** — Integration archives are now downloaded to temporary files and uploaded in chunks, reducing memory use for large releases.

---

## v3.2.1 - 2026-09-28

### Fixed

- **Integration cards after upgrades** — The installed integrations list now refreshes every few seconds while an upgraded integration reconnects, so temporary disconnected or disabled states clear without a page reload. The upgrade overlay also clears as soon as the install request finishes.

---

## v3.2.0 - 2026-09-28

### Added

- **More options on installed integrations** — The Configure/Reconfigure menu now offers Install another version, Backup Config, and Release Notes when available. Install another version lets you choose a release or enter an exact version tag.
- **Clearer available updates** — Installed integration cards show a yellow upward-arrow update action beside Configure/Reconfigure and an update option in the menu. The tooltip identifies the available version.
- **Docker update badges** — Externally managed integrations now show the available version on their cards and count toward the updates total. A tooltip explains that the update must be performed in Docker; Integration Manager does not offer an update action for these integrations.

### Changed

- **Firmware-aware upgrades** — When the Remote does not support in-place upgrades, Integration Manager shows a warning and disables in-place update and version-selection controls. The warning explains how to enable beta updates and upgrade to Remote firmware 2.9.3 or newer, or use Integration Manager v2.0.6. Automatic integration updates are also paused on unsupported Remotes.
- **Update status refresh** — The installed integrations list now refreshes automatically every minute.

### Fixed

- **Copy backup** — Copying backup JSON now has a fallback for browsers that do not provide clipboard access on HTTP local-network pages. If automatic copying is blocked, the backup text is selected and the page explains how to copy it manually.
- **Background entity checks** — Scheduled orphaned-entity checks no longer fail with a request-context error.
- **Version compatibility** — Manually entered integration versions that require migration are now rejected with an explanation before installation starts.

---

## v3.0.2 - 2026-08-18

### Fixed

- **Catalog identity matching** — Apple TV and Apple TV Siri Voice now remain distinct in the integration catalog. This prevents duplicate cards during searches and preserves Unfolded Circle as the Apple TV integration author.
- **Windows dropdown readability** — Native select menus now provide a high-contrast fallback palette for options, selected values, disabled values, and keyboard focus.

---

## v2.0.6 - 2026-07-17

### Added

- Firmware update notifications now include associated docks as well as the remote. The existing firmware-update notification preference controls both device types.

---

## v2.0.5 - 2025-05-24

### Fixes

- When running in docker no longer bind to the legacy web server port (8088)
  
---

## v2.0.4 - 2025-05-24

### Fixes

- When running in docker no longer bind to the legacy web server port (8088)
  
---

## v2.0.3 - 2025-05-20

### Fixes

- Corrects the issue where pages would load but would be unstyled. Thanks @jstnjx!
- CSS and JS refractoring. Thanks @jstnjx!

---

## v2.0.2 - 2025-05-17

### Fixes

- You will no longer receive notifications for beta releases if you do not have the setting `Show Beta Releses` checked
  - *NB* If the integration is released as final and then later changed to pre-release, a notification may still be sent
- When running in docker, integration manager will no longer offer an update button when an update is available
- No longer show `Select Version` option for integrations running in docker

## Previous v2.0.0 changes

### Changes

- The webserver port is changing. If you navigate to 8088 the remote will present a splash screen notifying you of the new port `9999` and will redirect you after 10 seconds. If you have any bookmarks or saved links, please update them after the redirect occurs.

### Added

- If you are running firmware 2.9.3 or later, all integrations can be updated in place! If you are running a version less than 2.9.3, functionality will remain for now but will be removed eventually.

- Fix sponsor links on `Your Integrations` page in certain situations. Thanks @henrikwidlund! #34
- When multiple remotes are configured and are running the same integrations, installing an update on one would cause the other remote to incorrectly report the update status. Thanks @henrikwidlund! #35

---

## v2.0.1 - 2025-05-16

### Fixes

- Fix sponsor links on `Your Integrations` page in certain situations. Thanks @henrikwidlund! #34
- When multiple remotes are configured and are running the same integrations, installing an update on one would cause the other remote to incorrectly report the update status. Thanks @henrikwidlund! #35

## Previous v2.0.0 changes

### Changes

- The webserver port is changing. If you navigate to 8088 the remote will present a splash screen notifying you of the new port `9999` and will redirect you after 10 seconds. If you have any bookmarks or saved links, please update them after the redirect occurs.

### Added

- If you are running firmware 2.9.3 or later, all integrations can be updated in place! If you are running a version less than 2.9.3, functionality will remain for now but will be removed eventually.

---

## v2.0.0 - 2025-05-15

### Changes

- The webserver port is changing. If you navigate to 8088 the remote will present a splash screen notifying you of the new port `9999` and will redirect you after 10 seconds. If you have any bookmarks or saved links, please update them after the redirect occurs.

### Added

- If you are running firmware 2.9.3 or later, all integrations can be updated in place! If you are running a version less than 2.9.3, functionality will remain for now but will be removed eventually.

---

## v1.7.4 - 2025-05-12

### Fixed

- In certain circumstances when adding a remote, a previously created api key would not be found and a failure would occur when registering a new one
- Additional remotes would sometimes be reported as offline incorrectly
- Asyncio error related to zeroconf has been squished

---

## v1.7.3 - 2026-05-03

### Fixed

- If you had multiple remotes configured in integration manager, in certain conditions, only the first remote would be reported as online

## Previous Release Notes

### Added

- **Sponsorship links** — Integration and available cards now show a heart button for developers who have set up sponsorship links. Hovering reveals platform options (GitHub Sponsors, Buy Me a Coffee, PayPal, Ko-fi, and more).
- **Unused activity entities diagnostic** — The diagnostics page now surfaces entities that are added to the activity but are not used anywhere inside the activity.
- **Offline Remote Improvements** - Remotes that are offline will no longer delay page loading PR/27 Thanks @henrikwidlund!
- **Developer homepage links** — The developer name on both installed and available integration cards is now a clickable link to the developer's homepage when one is provided in the registry.


### Changed

- **Diagnostics page layout** — Diagnostic sections are now collapsible. System Controls have been moved to the bottom of the page. Navigation buttons have correct colors in both light and dark mode.

### Fixed

- **Battery/dock restart** — When `shutdown_on_battery` is enabled and the remote is re-docked, the web server now correctly restarts. Previously, stale references left after undocking prevented the server from being created again.
- **Improved Version Detection** -- Previously, certain tags on a version would be misinterptred. PR/28 Thanks @henrikwidlund!
---

## v1.7.2 - 2026-05-02

### Added

- **Sponsorship links** — Integration and available cards now show a heart button for developers who have set up sponsorship links. Hovering reveals platform options (GitHub Sponsors, Buy Me a Coffee, PayPal, Ko-fi, and more).
- **Unused activity entities diagnostic** — The diagnostics page now surfaces entities that are added to the activity but are not used anywhere inside the activity.
- **Offline Remote Improvements** - Remotes that are offline will no longer delay page loading PR/27 Thanks @henrikwidlund!
- **Developer homepage links** — The developer name on both installed and available integration cards is now a clickable link to the developer's homepage when one is provided in the registry.


### Changed

- **Diagnostics page layout** — Diagnostic sections are now collapsible. System Controls have been moved to the bottom of the page. Navigation buttons have correct colors in both light and dark mode.

### Fixed

- **Battery/dock restart** — When `shutdown_on_battery` is enabled and the remote is re-docked, the web server now correctly restarts. Previously, stale references left after undocking prevented the server from being created again.
- **Improved Version Detection** -- Previously, certain tags on a version would be misinterptred. PR/28 Thanks @henrikwidlund!
---

## v1.6.7 - 2026-04-19

### Added

- **Self-update** — Integration Manager can now update itself directly from the web UI. Clicking it installs a temporary bootstrapper integration on the remote, which downloads the new IM release from GitHub, replaces the old installation, restores all settings and backups, then removes itself — no manual intervention required.
- **Firmware update check** — The diagnostics page now shows the current remote firmware version and highlights when a newer firmware release is available.

### Changed

- **Async web server** — Migrated from Flask to Quart (async-native). All route handlers are now `async`, enabling concurrent API calls without threading overhead.
- **Async API client** — `sync_api.py` rewritten to use `aiohttp` throughout, removing synchronous `requests` calls from route handlers.
- **Dependency updates** — `ucapi` bumped to `0.6.0`, `ucapi-framework` to `1.9.1`.

### Fixed

- **Docker backup support** — Integrations running in Docker containers can now be backed up correctly.
- **Entity reconfigure on update** — Fixed a bug where updating an integration would not restore your configured entities after an upgrade.

---

## v1.6.6 - 2026-04-19
### Added
- **Self-update** — Integration Manager can now update itself directly from the web UI. Clicking it installs a temporary bootstrapper integration on the remote, which downloads the new IM release from GitHub, replaces the old installation, restores all settings and backups, then removes itself — no manual intervention required.
- **Firmware update check** — The diagnostics page now shows the current remote firmware version and highlights when a newer firmware release is available.

### Changed
- **Async web server** — Migrated from Flask to Quart (async-native). All route handlers are now `async`, enabling concurrent API calls without threading overhead.
- **Async API client** — `sync_api.py` rewritten to use `aiohttp` throughout, removing synchronous `requests` calls from route handlers.
- **Dependency updates** — `ucapi` bumped to `0.6.0`, `ucapi-framework` to `1.9.1`.

### Fixed
- **Docker backup support** — Integrations running in Docker containers can now be backed up correctly.
- **Entity reconfigure on update** — Fixed a bug where updating an integration would not restore your configured entities after an upgrade.

---

## v1.6.5 - 2026-04-18
### Fixed
- **Updating page poll delay** — The `/updating` page now waits 15 seconds before starting to poll `/health`, giving the bootstrapper time to fully uninstall the old Integration Manager before the page tries to reconnect.

---

## v1.6.4 - 2026-04-18
### Fixed
- **Release artifact name** — Build workflow now produces `uc-intg-manager-<version>-aarch64.tar.gz` (was `uc-intg-intg_manager_driver-...`), matching the bootstrapper's asset pattern so self-updates can find the correct file.
- **Upgrade overlay delay** — Upgrade overlay now appears immediately on click rather than waiting for the HTMX indicator debounce delay, both from the direct update button and the version selector modal.

---

## v1.6.3 - 2026-04-18
### Fixed
- **Version selector downgrade** — All "Select Version" buttons on the Integration Manager card now correctly route through the self-update bootstrapper flow (`/api/self-update`) instead of the standard integration install route.

---

## v1.6.2 - 2026-04-18
### Fixed
- **SSL certificate verification** — GitHub API calls from the async `GitHubClient` now use a certifi-backed SSL context, resolving `CERTIFICATE_VERIFY_FAILED` errors when checking for updates on the remote.

---

## v1.6.1 - 2026-04-18
### Added
- **Self-update** — Integration Manager can now update itself directly from the web UI. Clicking it installs a temporary bootstrapper integration on the remote, which downloads the new IM release from GitHub, replaces the old installation, restores all settings and backups, then removes itself — no manual intervention required.
- **Firmware update check** — The diagnostics page now shows the current remote firmware version and highlights when a newer firmware release is available.

### Changed
- **Async web server** — Migrated from Flask to Quart (async-native). All route handlers are now `async`, enabling concurrent API calls without threading overhead.
- **Async API client** — `sync_api.py` rewritten to use `aiohttp` throughout, removing synchronous `requests` calls from route handlers.
- **Dependency updates** — `ucapi` bumped to `0.6.0`, `ucapi-framework` to `1.9.1`.

### Fixed
- **Docker backup support** — Integrations running in Docker containers can now be backed up correctly.
- **Entity reconfigure on update** — Fixed a bug where updating an integration would not restore your configured entities after an upgrade.

---

## v1.5.3 - 2026-03-12
### Added
- **Backup & restore for integrations** — One-click backup and restore of integration configurations, stored in `manager.json`. Backups survive Integration Manager updates and reinstalls.
- **Orphaned entity cleanup** — Detects and removes entity assignments left behind when an integration is deleted from the remote.

---

## v1.5.2 - 2026-02-23
### Added
- **Remote section in sidebar** — Quick-access links to the active remote's Web Configurator and Core REST API documentation
- **Integration log multi-select** — The service filter on the Integration Logs page now supports selecting multiple integrations simultaneously. Logs are merged and sorted newest-first. Download includes all selected services in a single file.
- **Styled log level picker** — The Log Level filter now uses the same custom dropdown style as the service selector, replacing the native browser select element.

### Fixed
- **Backup reliability** — Integration backups would intermittently fail because the manager polled for backup data before the integration had finished connecting to its device. The single fixed-delay GET is now replaced with a polling loop that waits up to 15 seconds for the integration to signal it is ready, eliminating the race condition.

---

## v1.0.2 - 2025-12-12
### Corrections
- More Pipeline fixes

## v1.0.1 - 2025-12-12
### Corrections
- Pipeline fixes

## v1.0.0 - 2025-12-12
