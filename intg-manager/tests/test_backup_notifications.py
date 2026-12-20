"""Remote backups do not count toward integration error notifications."""

import asyncio
from unittest.mock import AsyncMock, Mock

from notification_manager import CONSECUTIVE_THRESHOLD, NotificationManager
from notification_settings import NotificationSettings


def test_backup_suppresses_errors_and_restarts_failure_tracking(monkeypatch):
    monkeypatch.setattr(NotificationManager, "_load_notification_state", Mock())
    manager = NotificationManager("backup-remote")
    monkeypatch.setattr(manager, "_save_notification_state", Mock())
    settings = NotificationSettings()
    settings.ntfy.enabled = True
    monkeypatch.setattr(manager, "_load_settings", lambda: settings)
    manager._service.send_all = AsyncMock()
    manager._consecutive_errors["driver"] = CONSECUTIVE_THRESHOLD

    async def run():
        for _ in range(CONSECUTIVE_THRESHOLD + 2):
            await manager.notify_integration_error_state("driver", "Driver", "DISCONNECTED", backup_running=True)
        manager._service.send_all.assert_not_awaited()
        assert "driver" not in manager._consecutive_errors
        manager._save_notification_state.assert_called_once()

        # Persistent failures still alert after a fresh grace period following the backup.
        for _ in range(CONSECUTIVE_THRESHOLD):
            await manager.notify_integration_error_state("driver", "Driver", "DISCONNECTED")
        manager._service.send_all.assert_not_awaited()
        await manager.notify_integration_error_state("driver", "Driver", "DISCONNECTED")
        manager._service.send_all.assert_awaited_once()

        # A later backup must preserve deduplication for an already reported error.
        await manager.notify_integration_error_state("driver", "Driver", "DISCONNECTED", backup_running=True)
        for _ in range(CONSECUTIVE_THRESHOLD + 1):
            await manager.notify_integration_error_state("driver", "Driver", "DISCONNECTED")
        manager._service.send_all.assert_awaited_once()

    asyncio.run(run())
