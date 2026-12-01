"""Webview defaults and framework registration without network or device access."""

import asyncio
import os
import sys
from unittest.mock import AsyncMock, Mock

import pytest
from ucapi import EntityTypes

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import manager_webview  # noqa: E402
from const import RemoteConfig  # noqa: E402
from device import IntegrationManagerDevice  # noqa: E402
from driver import IntegrationManagerDriver  # noqa: E402
from manager_webview import IntegrationManagerWebView, manager_webview_url  # noqa: E402


@pytest.fixture
def remote(monkeypatch, tmp_path):
    monkeypatch.setenv("UC_CONFIG_HOME", str(tmp_path))
    monkeypatch.delenv("UC_INTG_MANAGER_WEBVIEW_URL", raising=False)
    monkeypatch.delenv("UC_INTEGRATION_INTERFACE", raising=False)
    monkeypatch.setattr(manager_webview, "WEB_SERVER_PORT", 9999)
    return RemoteConfig(
        identifier="remote_123", name="Living room", address="192.0.2.20"
    )


def test_remote_defaults_and_framework_registration(remote):
    async def run():
        driver = IntegrationManagerDriver(
            device_class=IntegrationManagerDevice,
            entity_classes=[IntegrationManagerWebView],
        )
        driver.register_available_entities(remote, Mock())
        (definition,) = driver.api.available_entities.get_all()
        assert definition["entity_id"] == "webview.remote_123"
        assert definition["entity_type"] == EntityTypes.WEBVIEW
        assert definition["name"] == {"en": "Integration Manager"}
        assert definition["options"] == {
            "url": "http://127.0.0.1:9999/manager/remote",
            "user_agent": "default",
            "zoom": 100,
            "background_color": "#101a2d",
            "show_navigation": False,
            "reload_interval": 0,
            "device_api": True,
        }
        assert not definition.get("attributes")
        assert not definition["features"]
        assert (
            driver.device_from_entity_id(definition["entity_id"]) == remote.identifier
        )

    asyncio.run(run())


@pytest.mark.parametrize("supported", [{"webview"}, {"switch", "media_player"}])
def test_only_capable_remotes_receive_the_entity(remote, supported):
    async def run():
        driver = IntegrationManagerDriver(
            device_class=IntegrationManagerDevice,
            entity_classes=[IntegrationManagerWebView],
        )
        driver.register_available_entities(remote, Mock())
        driver.api._get_client_supported_entity_types = AsyncMock(
            return_value=supported
        )
        driver.api._send_ws_response = AsyncMock()
        await driver.api._get_available_entities(Mock(), 1)
        response = driver.api._send_ws_response.call_args.args[-1]
        assert bool(response["available_entities"]) == ("webview" in supported)

    asyncio.run(run())


def test_respects_manager_port(remote, monkeypatch):
    monkeypatch.setattr(manager_webview, "WEB_SERVER_PORT", 8123)
    assert manager_webview_url(remote.address) == "http://127.0.0.1:8123/manager/remote"


@pytest.mark.parametrize(
    "interface,host", [("192.0.2.10", "192.0.2.10"), ("2001:db8::10", "[2001:db8::10]")]
)
def test_external_host_is_not_the_managed_remote(remote, monkeypatch, interface, host):
    monkeypatch.setenv("UC_CONFIG_HOME", "/config")
    monkeypatch.setenv("UC_INTEGRATION_INTERFACE", interface)
    assert manager_webview_url(remote.address) == f"http://{host}:9999/manager/remote"


@pytest.mark.parametrize("interface", ["", "0.0.0.0", "::"])
def test_external_wildcard_uses_local_route_without_sending_packets(
    remote, monkeypatch, interface
):
    monkeypatch.delenv("UC_CONFIG_HOME")
    monkeypatch.setenv("UC_INTEGRATION_INTERFACE", interface)
    route = Mock()
    route.getsockname.return_value = ("192.0.2.10", 12345)
    context = Mock()
    context.__enter__ = Mock(return_value=route)
    context.__exit__ = Mock(return_value=False)
    monkeypatch.setattr(manager_webview.socket, "socket", Mock(return_value=context))
    assert (
        manager_webview_url(remote.address) == "http://192.0.2.10:9999/manager/remote"
    )
    route.connect.assert_called_once_with((remote.address, 80))
    route.send.assert_not_called()
    route.sendto.assert_not_called()


def test_external_no_route_does_not_prevent_registration(remote, monkeypatch):
    monkeypatch.setenv("UC_CONFIG_HOME", "/config")
    monkeypatch.setattr(
        manager_webview.socket, "socket", Mock(side_effect=OSError("no route"))
    )
    monkeypatch.setattr(
        manager_webview.socket, "gethostname", Mock(return_value="manager.local")
    )
    assert (
        manager_webview_url(remote.address)
        == "http://manager.local:9999/manager/remote"
    )


def test_explicit_url_supports_published_docker_ports(remote, monkeypatch):
    monkeypatch.setenv(
        "UC_INTG_MANAGER_WEBVIEW_URL", "https://manager.example:8443/manager/remote"
    )
    assert (
        manager_webview_url(remote.address)
        == "https://manager.example:8443/manager/remote"
    )


@pytest.mark.parametrize(
    "url",
    [
        "/manager/remote",
        "file:///manager/remote",
        "http://",
        "http://user:secret@manager/manager/remote",
    ],
)
def test_invalid_or_credential_bearing_url_is_rejected(remote, monkeypatch, url):
    monkeypatch.setenv("UC_INTG_MANAGER_WEBVIEW_URL", url)
    with pytest.raises(ValueError, match="HTTP"):
        manager_webview_url(remote.address)
