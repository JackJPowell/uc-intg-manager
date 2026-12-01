"""Remote-scoped status snapshots shared by the web server and driver loops."""

from dataclasses import dataclass
from threading import Lock

from ucapi import sensor


@dataclass(frozen=True)
class IntegrationStatus:
    """Counts from one complete installed-integration scan."""

    state: sensor.States = sensor.States.UNKNOWN
    updates_available: int | None = None
    integrations_with_errors: int | None = None


_statuses: dict[str, IntegrationStatus] = {}
_lock = Lock()


def get_integration_status(remote_id: str) -> IntegrationStatus:
    """Read an immutable snapshot without crossing event-loop boundaries."""
    with _lock:
        return _statuses.get(remote_id, IntegrationStatus())


def set_integration_status(remote_id: str, updates: int, errors: int) -> None:
    """Publish counts only after a complete scan."""
    with _lock:
        _statuses[remote_id] = IntegrationStatus(sensor.States.ON, updates, errors)


def invalidate_integration_status(remote_id: str) -> None:
    """Do not expose stale counts as healthy measurements after a failed scan."""
    with _lock:
        _statuses[remote_id] = IntegrationStatus(sensor.States.UNAVAILABLE)
