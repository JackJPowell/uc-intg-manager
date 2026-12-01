"""Integration Manager's Remote-sized web view entity."""

import logging
import os
import socket
from typing import TYPE_CHECKING
from urllib.parse import urlsplit

from const import WEB_SERVER_PORT, RemoteConfig
from ucapi import EntityTypes, webview
from ucapi_framework import WebViewEntity, create_entity_id

if TYPE_CHECKING:
    from device import IntegrationManagerDevice

_LOG = logging.getLogger(__name__)


def manager_webview_url(remote_address: str) -> str:
    """Return an address reachable by the Remote, rather than a bind address."""
    override = os.getenv("UC_INTG_MANAGER_WEBVIEW_URL", "").strip()
    if override:
        parsed = urlsplit(override)
        if (
            parsed.scheme not in ("http", "https")
            or not parsed.hostname
            or parsed.username is not None
            or parsed.password is not None
        ):
            raise ValueError(
                "UC_INTG_MANAGER_WEBVIEW_URL must be an HTTP(S) URL without credentials"
            )
        return override

    config_home = os.getenv("UC_CONFIG_HOME", "")
    host = "127.0.0.1"
    if not config_home or config_home.startswith("/config"):
        # External installs need the manager host's address, not the managed Remote's.
        host = os.getenv("UC_INTEGRATION_INTERFACE", "").strip().strip("[]")
        if host in ("", "0.0.0.0", "::"):
            try:
                family = socket.AF_INET6 if ":" in remote_address else socket.AF_INET
                # UDP connect selects a route without sending a packet.
                with socket.socket(family, socket.SOCK_DGRAM) as route:
                    route.connect((remote_address, 80))
                    host = route.getsockname()[0]
            except OSError:
                host = socket.gethostname()
                _LOG.warning(
                    "Could not determine the manager's LAN address; using %s. "
                    "Set UC_INTG_MANAGER_WEBVIEW_URL if the Remote cannot reach it.",
                    host,
                )
    if ":" in host:
        host = f"[{host}]"
    return f"http://{host}:{WEB_SERVER_PORT}/manager/remote"


class IntegrationManagerWebView(WebViewEntity):
    """Open the manager's dedicated Remote interface with native button defaults."""

    def __init__(
        self, config_device: RemoteConfig, _device: "IntegrationManagerDevice"
    ) -> None:
        super().__init__(
            create_entity_id(EntityTypes.WEBVIEW, config_device.identifier),
            {"en": "Integration Manager"},
            options={
                webview.Options.URL: manager_webview_url(config_device.address),
                webview.Options.USER_AGENT: webview.UserAgent.DEFAULT,
                webview.Options.ZOOM: 100,
                webview.Options.BACKGROUND_COLOR: "#101a2d",
                webview.Options.SHOW_NAVIGATION: False,
                webview.Options.RELOAD_INTERVAL: 0,
                webview.Options.DEVICE_API: True,
            },
            icon="uc:globe",
            description={
                "en": "Manage integrations, inspect entity issues, and control your Remote."
            },
        )
        # Core manages availability. Remote UI executes webview commands directly.
