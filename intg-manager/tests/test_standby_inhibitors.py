"""Install/update actions hold a temporary inhibitor and remove their own ID."""

import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

import web_server as ws


@pytest.fixture
def remote(monkeypatch):
    client = SimpleNamespace(
        api=SimpleNamespace(),
        system=SimpleNamespace(set_standby_inhibitor=AsyncMock(), remove_standby_inhibitor=AsyncMock()),
    )
    monkeypatch.setattr(ws, "_remote_clients", {"remote": client})
    monkeypatch.setattr(ws, "get_active_remote_id", lambda: "remote")
    monkeypatch.setattr(ws, "_get_active_remote_client", lambda: client)
    monkeypatch.setattr(ws, "_operation_states", {})
    monkeypatch.setattr(ws, "_operation_locks", {})
    monkeypatch.setattr(ws, "_inplace_upgrade_available", lambda _: True)
    return client


def assert_removed(client, delay=120):
    client.system.set_standby_inhibitor.assert_awaited_once()
    call = client.system.set_standby_inhibitor.await_args
    assert call.kwargs["delay"] == delay
    assert call.kwargs["who"] == "Integration Manager"
    assert call.args[0].startswith("intg-manager-")
    client.system.remove_standby_inhibitor.assert_awaited_once_with(call.args[0])


@pytest.mark.parametrize("outcome", ["success", "error", "timeout", "cancel", "create-error", "remove-error"])
def test_inhibitor_cleanup_on_every_exit(remote, outcome):
    if outcome == "create-error":
        remote.system.set_standby_inhibitor.side_effect = ws.UnfurledError("response lost")
    if outcome == "remove-error":
        remote.system.remove_standby_inhibitor.side_effect = ws.UnfurledError("Remote restarting")

    async def run():
        entered = asyncio.Event()

        async def operation():
            async with ws._standby_inhibitor(remote):
                entered.set()
                if outcome == "error":
                    raise ValueError("install failed")
                if outcome in ("timeout", "cancel"):
                    await asyncio.Event().wait()

        if outcome == "cancel":
            task = asyncio.create_task(operation())
            await entered.wait()
            task.cancel()
            with pytest.raises(asyncio.CancelledError):
                await task
        elif outcome == "timeout":
            with pytest.raises(TimeoutError):
                async with asyncio.timeout(0.01):
                    await operation()
        elif outcome in ("error", "create-error"):
            with pytest.raises(ValueError if outcome == "error" else ws.UnfurledError):
                await operation()
        else:
            await operation()

    asyncio.run(run())
    assert_removed(remote)


@pytest.mark.parametrize("action", ["install", "update", "version-update", "bundle-update", "self-update"])
@pytest.mark.parametrize("fails", [False, True], ids=["success", "failure"])
def test_all_integration_install_paths_are_protected(remote, monkeypatch, action, fails):
    installs = []

    class Archive:
        filename = "release.tar.gz"
        size = 123

        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        async def install(self, api, *, update=False):
            remote.system.set_standby_inhibitor.assert_awaited_once()
            remote.system.remove_standby_inhibitor.assert_not_awaited()
            assert api is remote.api
            installs.append(update)
            if fails:
                raise ws.UnfurledError("install failed")

    async def prepare(*args, **kwargs):
        remote.system.set_standby_inhibitor.assert_awaited_once()
        remote.system.remove_standby_inhibitor.assert_not_awaited()
        return Archive()

    async def build(*args):
        return {"updates": 1}, await prepare()

    integration = ws.IntegrationInfo(
        instance_id="demo.main",
        driver_id="demo",
        name="Demo",
        version="1.0",
        home_page="https://github.com/example/demo",
        custom=True,
        can_update=True,
        bundle_driver={"driver_id": "demo"} if action == "bundle-update" else None,
    )
    monkeypatch.setattr(ws, "_github_client", SimpleNamespace(download_release_asset=prepare))
    monkeypatch.setattr(ws._bundle_client, "build_update", build)
    monkeypatch.setattr(ws, "_get_installed_integrations", AsyncMock(return_value=[integration]))
    monkeypatch.setattr(ws, "_get_category_name_map", lambda: {})
    monkeypatch.setattr(ws, "_integration_api_model", lambda item: {})
    monkeypatch.setattr(ws, "load_registry", lambda: [{"id": "demo", "repository": integration.home_page}])
    monkeypatch.setattr(ws, "_updated_integration_response", AsyncMock(return_value={"data": {}}))
    monkeypatch.setattr(ws, "_self_update_pending", True)

    async def run():
        if action == "self-update":
            await ws._do_self_update_inplace("remote", "example", "manager", "*.tar.gz", "v2.0")
            assert ws._self_update_pending is not fails
        else:
            path = "/?version=v2.0" if action == "version-update" else "/"
            async with ws.app.test_request_context(path, method="POST"):
                result = await (
                    ws.install_integration("demo") if action == "install" else ws.update_integration_inplace("demo")
                )
                if fails:
                    assert result[1] == 502

    asyncio.run(run())
    assert installs == [action != "install"]
    assert_removed(remote)
    assert not ws._operation_state_for("remote").in_progress


def test_inhibitors_have_unique_ids_and_stay_on_the_original_remote(remote):
    other = SimpleNamespace(
        system=SimpleNamespace(set_standby_inhibitor=AsyncMock(), remove_standby_inhibitor=AsyncMock())
    )

    async def run():
        async with ws._standby_inhibitor(remote):
            async with ws._standby_inhibitor(other, installs=3):
                assert (
                    remote.system.set_standby_inhibitor.await_args.args[0]
                    != other.system.set_standby_inhibitor.await_args.args[0]
                )

    asyncio.run(run())
    assert_removed(remote)
    assert_removed(other, delay=360)
