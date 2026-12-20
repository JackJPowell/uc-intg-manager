"""Backups of drivers built on the Unfolded Circle Rust SDK use its advanced setup menu."""

import asyncio
from unittest.mock import AsyncMock, Mock

import pytest
from unfurled.helpers.exceptions import UnfurledError

import backup_service

SDK_DRIVER = {"setup_data_schema": {"settings": [{"id": "info"}, {"id": "uc.expert", "field": {"checkbox": {}}}]}}


def _page(*settings):
    return {"state": "WAIT_USER_ACTION", "require_user_action": {"input": {"settings": list(settings)}}}


def _menu(*actions):
    items = [{"id": action, "label": {"en": action}} for action in actions]
    return _page({"id": "uc.action", "field": {"dropdown": {"value": actions[0], "items": items}}})


CONFIG_PAGE = _page({"id": "uc.config", "field": {"textarea": {"value": '[{"id": "dev1"}]'}}})


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(backup_service, "API_DELAY", 0)
    api = Mock()
    api.saved = Mock(return_value=True)
    monkeypatch.setattr(backup_service, "save_backup", api.saved)
    api.get_driver = AsyncMock(return_value=SDK_DRIVER)
    api.post_integration_setup = AsyncMock(return_value={"state": "SETUP"})
    api.put_integration_setup = AsyncMock(return_value={"state": "SETUP"})
    api.delete_integration_setup = AsyncMock(return_value={})
    api.get_integration_setup = AsyncMock()
    return api


def test_sdk_backup_uses_advanced_menu(client):
    # The page before the PUT may still be served once after it.
    client.get_integration_setup.side_effect = [
        {"state": "SETUP"},
        _menu("configure", "add", "backup", "restore"),
        _menu("configure", "add", "backup", "restore"),
        CONFIG_PAGE,
    ]

    result = asyncio.run(backup_service.backup_integration(client, "denonavr_rs", remote_id="r1"))

    assert result == '[{"id": "dev1"}]'
    client.post_integration_setup.assert_awaited_once_with(
        {"driver_id": "denonavr_rs", "reconfigure": True, "setup_data": {"uc.expert": "true"}}
    )
    client.put_integration_setup.assert_awaited_once_with("denonavr_rs", {"uc.action": "backup"})
    client.delete_integration_setup.assert_awaited_once_with("denonavr_rs")
    client.saved.assert_called_once_with("denonavr_rs", '[{"id": "dev1"}]', "r1")


def test_sdk_backup_without_backup_action_ends_setup(client):
    client.get_integration_setup.side_effect = [_menu("add", "restore")]

    assert asyncio.run(backup_service.backup_integration(client, "denonavr_rs")) is None
    client.put_integration_setup.assert_not_awaited()
    client.delete_integration_setup.assert_awaited_once_with("denonavr_rs")
    client.saved.assert_not_called()


def test_sdk_backup_times_out_without_config_page(client, monkeypatch):
    monkeypatch.setattr(backup_service, "SETUP_PAGE_TIMEOUT", 0.05)
    client.get_integration_setup.side_effect = None
    client.get_integration_setup.return_value = _menu("backup")

    assert asyncio.run(backup_service.backup_integration(client, "denonavr_rs")) is None
    client.put_integration_setup.assert_awaited_once()
    client.delete_integration_setup.assert_awaited_once_with("denonavr_rs")
    client.saved.assert_not_called()


def test_driver_without_expert_field_uses_choice_flow(client):
    client.get_driver.return_value = {"setup_data_schema": {"settings": [{"id": "info"}]}}
    client.get_integration_setup.side_effect = [_page({"id": "choice", "field": {"dropdown": {"value": "dev1"}}})] + [
        _page({"id": "backup_data", "field": {"textarea": {"value": "[]"}}})
    ]

    assert asyncio.run(backup_service.backup_integration(client, "py_driver", remote_id="r1")) == "[]"
    client.post_integration_setup.assert_awaited_once_with(
        {"driver_id": "py_driver", "reconfigure": True, "setup_data": {}}
    )
    client.put_integration_setup.assert_awaited_once_with(
        "py_driver", {"choice": "dev1", "action": "backup", "backup_data": "[]"}
    )


def test_driver_read_failure_uses_choice_flow(client):
    client.get_driver.side_effect = UnfurledError("down")
    client.get_integration_setup.side_effect = [
        _page({"id": "choice", "field": {"dropdown": {"value": "dev1"}}}),
        _page({"id": "backup_data", "field": {"textarea": {"value": "[]"}}}),
    ]

    assert asyncio.run(backup_service.backup_integration(client, "py_driver")) == "[]"
    client.post_integration_setup.assert_awaited_once_with(
        {"driver_id": "py_driver", "reconfigure": True, "setup_data": {}}
    )


def test_sdk_backup_api_error_ends_setup_once(client):
    client.get_integration_setup.side_effect = UnfurledError("down")

    assert asyncio.run(backup_service.backup_integration(client, "denonavr_rs")) is None
    client.delete_integration_setup.assert_awaited_once_with("denonavr_rs")
    client.saved.assert_not_called()


def test_sdk_backup_start_error_does_not_end_setup(client):
    # The running setup may be the user's.
    client.post_integration_setup.side_effect = UnfurledError("setup running")

    assert asyncio.run(backup_service.backup_integration(client, "denonavr_rs")) is None
    client.delete_integration_setup.assert_not_awaited()
    client.saved.assert_not_called()
