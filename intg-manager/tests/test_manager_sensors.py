"""Count sensors use background scan results and remain scoped to their Remote."""

import asyncio
import os
import sys
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest
from pyee.asyncio import AsyncIOEventEmitter
from ucapi import sensor
from ucapi_framework import DeviceEvents

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from unfurled.helpers.exceptions import UnfurledError

import device as device_module
import web_server as ws
from const import RemoteConfig
from device import IntegrationManagerDevice
from driver import IntegrationManagerDriver
from integration_status import (
    get_integration_status,
    invalidate_integration_status,
    set_integration_status,
)
from manager_sensor import IntegrationsWithErrorsSensor, UpdatesAvailableSensor


@pytest.fixture
def remote_id():
    return "sensor_test_remote"


@pytest.fixture
def scan(monkeypatch, remote_id):
    states = ["CONNECTED", "ERROR", "DISCONNECTED", "AUTHENTICATION_ERROR", "CONNECTED"]
    instances = [
        {"id": f"instance-{i}", "driver_id": f"driver-{i}", "device_state": state} for i, state in enumerate(states)
    ]
    drivers = [
        {
            "driver_id": f"driver-{i}",
            "driver_type": "LOCAL" if i == 4 else "CUSTOM",
            "version": "1.0.0",
            "name": {"en": f"Driver {i}"},
        }
        for i in range(6)
    ]
    api = SimpleNamespace(
        get_integrations=AsyncMock(return_value=instances),
        get_drivers=AsyncMock(return_value=drivers),
        get_backup_jobs=AsyncMock(return_value=[]),
    )
    monkeypatch.setitem(ws._remote_clients, remote_id, SimpleNamespace(api=api))
    monkeypatch.setitem(ws._remote_online, remote_id, True)
    monkeypatch.setattr(ws, "load_registry", lambda: [])
    monkeypatch.setattr(ws, "_bundle_driver_data", AsyncMock(return_value=None))
    monkeypatch.setattr(
        ws,
        "_get_version_cache",
        lambda _: {f"driver-{i}": {"has_update": True, "latest": "2.0.0"} for i in (0, 2, 4, 5)},
    )
    monkeypatch.setattr(
        ws,
        "get_notification_manager",
        Mock(return_value=Mock(notify_integration_error_state=AsyncMock())),
    )
    invalidate_integration_status(remote_id)
    return api


def test_background_check_counts_updates_and_problem_states(remote_id, scan):
    server = object.__new__(ws.WebServer)
    asyncio.run(server.check_error_states(remote_id))
    status = get_integration_status(remote_id)
    assert status.state == sensor.States.ON
    assert status.updates_available == 3  # Official driver update flags are excluded, as in the UI.
    assert status.integrations_with_errors == 3
    scan.get_integrations.assert_awaited_once()
    scan.get_drivers.assert_awaited_once()


@pytest.mark.parametrize(
    ("jobs", "backup_running"),
    [
        ([], False),
        ([{"state": "COMPLETED"}], False),
        ([{"state": "FAILED"}], False),
        ([{"state": "CANCELLED"}], False),
        ([{"state": "RUNNING"}], True),
        ([{"state": "COMPLETED"}, {"state": "RUNNING"}], True),
    ],
)
def test_error_notifications_check_backup_once_per_remote_scan(remote_id, scan, monkeypatch, jobs, backup_running):
    scan.get_backup_jobs.return_value = jobs
    notifications = Mock(notify_integration_error_state=AsyncMock())
    get_manager = Mock(return_value=notifications)
    monkeypatch.setattr(ws, "get_notification_manager", get_manager)

    asyncio.run(object.__new__(ws.WebServer).check_error_states(remote_id))

    scan.get_backup_jobs.assert_awaited_once_with()
    assert notifications.notify_integration_error_state.await_count == 3
    for call in notifications.notify_integration_error_state.await_args_list:
        assert call.kwargs == {"backup_running": backup_running}
    assert all(call.args == (remote_id,) for call in get_manager.call_args_list)
    # Backup suppression does not hide actual integration states from sensors.
    assert get_integration_status(remote_id).integrations_with_errors == 3


def test_backup_check_failure_keeps_normal_error_notifications(remote_id, scan, monkeypatch):
    scan.get_backup_jobs.side_effect = UnfurledError("unsupported firmware")
    notifications = Mock(notify_integration_error_state=AsyncMock())
    monkeypatch.setattr(ws, "get_notification_manager", Mock(return_value=notifications))

    asyncio.run(object.__new__(ws.WebServer).check_error_states(remote_id))

    scan.get_backup_jobs.assert_awaited_once_with()
    assert notifications.notify_integration_error_state.await_count == 3
    assert all(
        call.kwargs == {"backup_running": False}
        for call in notifications.notify_integration_error_state.await_args_list
    )


def test_healthy_scan_does_not_query_backup_jobs(remote_id, scan):
    for instance in scan.get_integrations.return_value:
        instance["device_state"] = "CONNECTED"

    asyncio.run(object.__new__(ws.WebServer).check_error_states(remote_id))

    scan.get_backup_jobs.assert_not_awaited()


@pytest.mark.parametrize("endpoint", ["get_integrations", "get_drivers"])
def test_partial_scan_is_unavailable_instead_of_zero(remote_id, scan, endpoint):
    set_integration_status(remote_id, 9, 9)
    getattr(scan, endpoint).side_effect = UnfurledError("unreachable")
    asyncio.run(ws._get_installed_integrations(remote_id))
    status = get_integration_status(remote_id)
    assert status.state == sensor.States.UNAVAILABLE
    assert status.updates_available is None
    assert status.integrations_with_errors is None


def test_empty_scan_is_a_valid_zero(remote_id, scan):
    scan.get_integrations.return_value = []
    scan.get_drivers.return_value = []
    asyncio.run(ws._get_installed_integrations(remote_id))
    status = get_integration_status(remote_id)
    assert status.state == sensor.States.ON
    assert (status.updates_available, status.integrations_with_errors) == (0, 0)


def test_offline_remote_invalidates_previous_counts(remote_id, monkeypatch):
    monkeypatch.setattr(ws, "_remote_online", {})
    set_integration_status(remote_id, 3, 2)
    ws.set_remote_online(remote_id, False)
    assert get_integration_status(remote_id).state == sensor.States.UNAVAILABLE


def test_failed_background_check_invalidates_counts(remote_id, scan, monkeypatch):
    set_integration_status(remote_id, 3, 2)
    monkeypatch.setattr(
        ws,
        "_get_installed_integrations",
        AsyncMock(side_effect=RuntimeError("bad response")),
    )
    asyncio.run(object.__new__(ws.WebServer).check_error_states(remote_id))
    assert get_integration_status(remote_id).state == sensor.States.UNAVAILABLE


def test_missing_client_does_not_publish_a_zero(remote_id, monkeypatch):
    monkeypatch.setattr(ws, "_remote_clients", {})
    set_integration_status(remote_id, 3, 2)
    asyncio.run(ws._get_installed_integrations(remote_id))
    assert get_integration_status(remote_id).state == sensor.States.UNAVAILABLE


def test_sensor_registration_push_updates_and_remote_isolation():
    async def run():
        driver = IntegrationManagerDriver(
            device_class=IntegrationManagerDevice,
            entity_classes=[UpdatesAvailableSensor, IntegrationsWithErrorsSensor],
        )
        first = SimpleNamespace(identifier="sensor_first", is_connected=True, events=AsyncIOEventEmitter())
        second = SimpleNamespace(identifier="sensor_second", is_connected=True, events=AsyncIOEventEmitter())
        for device in (first, second):
            config = RemoteConfig(
                identifier=device.identifier,
                name=device.identifier,
                address="192.0.2.1",
            )
            driver.register_available_entities(config, device)
        assert len(driver.api.available_entities.get_all()) == 4
        for entity in driver.api.available_entities.get_all():
            assert entity["entity_type"] == "sensor"
            assert entity["device_class"] == "custom"
            assert entity["options"]["decimals"] == 0
            obj = driver.api.available_entities.get(entity["entity_id"])
            driver.api.configured_entities.add(obj)
        set_integration_status(first.identifier, 3, 2)
        set_integration_status(second.identifier, 7, 0)
        first.events.emit(DeviceEvents.UPDATE)
        second.events.emit(DeviceEvents.UPDATE)
        await first.events.wait_for_complete()
        await second.events.wait_for_complete()
        updates = driver.api.configured_entities.get("sensor.sensor_first.updates_available")
        errors = driver.api.configured_entities.get("sensor.sensor_first.integrations_with_errors")
        other = driver.api.configured_entities.get("sensor.sensor_second.updates_available")
        assert updates.attributes == {"state": "ON", "value": 3}
        assert errors.attributes == {"state": "ON", "value": 2}
        assert other.attributes == {"state": "ON", "value": 7}
        invalidate_integration_status(first.identifier)
        await updates.sync_state()
        assert updates.state == sensor.States.UNAVAILABLE
        assert other.state == sensor.States.ON
        set_integration_status(first.identifier, 0, 0)
        await updates.sync_state()
        assert updates.state == sensor.States.ON
        assert updates.value == 0
        first.is_connected = False
        await updates.sync_state()
        assert updates.state == sensor.States.UNAVAILABLE

    asyncio.run(run())


def test_poll_pushes_sensor_updates_even_without_a_web_page(monkeypatch, remote_id):
    async def run():
        monkeypatch.setattr(device_module, "register_remote_config", Mock())
        monkeypatch.setattr(IntegrationManagerDevice, "_ensure_remote_in_manager_json", Mock())
        monkeypatch.setattr(device_module, "_web_server_instance", None)
        device = IntegrationManagerDevice(RemoteConfig(remote_id, "Remote", "192.0.2.1"), asyncio.get_running_loop())
        device._is_external = True
        device._check_web_server_health = AsyncMock()
        device.push_update = Mock()
        set_integration_status(remote_id, 2, 1)
        try:
            await device.poll_device()
            device.push_update.assert_called_once()
            assert get_integration_status(remote_id).state == sensor.States.UNAVAILABLE
        finally:
            await device._client.close()

    asyncio.run(run())
