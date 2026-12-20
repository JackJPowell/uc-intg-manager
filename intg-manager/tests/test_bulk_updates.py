"""Manual batches share nightly eligibility, sequencing, and operation protection."""

import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

import web_server as ws


@pytest.fixture
def batch(monkeypatch):
    def integration(driver_id, **kwargs):
        return ws.IntegrationInfo(
            instance_id=f"{driver_id}.main",
            driver_id=driver_id,
            name=driver_id,
            version="1.0",
            custom=True,
            update_available=True,
            can_update=True,
            **kwargs,
        )

    items = [
        integration("first"),
        integration("first"),
        integration("second"),
        integration("third"),
        integration("docker", external=True),
        integration("official", official=True),
        integration("manager", self_managed=True),
    ]
    blocked = integration("blocked")
    blocked.can_update = False
    current = integration("current")
    current.update_available = False
    items.extend([blocked, current])
    apply = AsyncMock(return_value=True)
    refresh = AsyncMock()
    monkeypatch.setattr(
        ws,
        "_remote_clients",
        {
            "remote": SimpleNamespace(
                system=SimpleNamespace(set_standby_inhibitor=AsyncMock(), remove_standby_inhibitor=AsyncMock())
            )
        },
    )
    monkeypatch.setattr(ws, "_get_active_remote_client", lambda: ws._remote_clients["remote"])
    monkeypatch.setattr(ws, "get_active_remote_id", lambda: "remote")
    monkeypatch.setattr(ws, "is_remote_online", lambda _: True)
    monkeypatch.setattr(ws, "_inplace_upgrade_available", lambda _: True)
    monkeypatch.setattr(ws, "_operation_states", {})
    monkeypatch.setattr(ws, "_operation_locks", {})
    monkeypatch.setattr(ws, "_github_client", SimpleNamespace())
    monkeypatch.setattr(ws, "_get_installed_integrations", AsyncMock(return_value=items))
    monkeypatch.setattr(ws, "_apply_inplace_update", apply)
    monkeypatch.setattr(ws, "_refresh_version_cache", refresh)
    # Manual batches must not depend on the auto-update setting or Remote usage.
    monkeypatch.setattr(ws.Settings, "load", lambda **_: pytest.fail("Manual batch loaded nightly settings"))
    monkeypatch.setattr(ws, "_automatic_update_is_safe", AsyncMock(side_effect=AssertionError("Manual safety check")))
    return SimpleNamespace(items=items, apply=apply, refresh=refresh, system=ws._remote_clients["remote"].system)


async def submit():
    async with ws.app.test_request_context("/api/v1/integrations/update-all", method="POST"):
        result = await ws.api_v1_update_all_integrations()
        response, status = result if isinstance(result, tuple) else (result, 200)
        return await response.get_json(), status


def test_manual_batch_filters_deduplicates_and_continues_after_failure(batch):
    async def apply(item, remote_id, *, automatic):
        assert remote_id == "remote" and automatic is False
        assert ws._operation_state_for(remote_id).in_progress
        if item.driver_id == "second":
            raise ws.UnfurledError("install failed")
        return True

    batch.apply.side_effect = apply
    payload, status = asyncio.run(submit())

    assert status == 200
    assert [item["id"] for item in payload["data"]["updated"]] == ["first", "third"]
    assert payload["data"]["failed"] == [{"id": "second", "name": "second", "message": "install failed"}]
    assert payload["data"]["remaining"] == 0
    assert payload["data"]["stoppedReason"] is None
    assert [call.args[0].driver_id for call in batch.apply.await_args_list] == ["first", "second", "third"]
    batch.refresh.assert_awaited_once_with("remote")
    assert not ws._operation_state_for("remote").in_progress
    batch.system.remove_standby_inhibitor.assert_awaited_once_with(
        batch.system.set_standby_inhibitor.await_args.args[0]
    )
    assert batch.system.set_standby_inhibitor.await_args.kwargs["delay"] == 360


@pytest.mark.parametrize("blocked", ["offline", "firmware", "busy"])
def test_manual_batch_rejects_unavailable_or_busy_remote(batch, monkeypatch, blocked):
    if blocked == "offline":
        monkeypatch.setattr(ws, "is_remote_online", lambda _: False)
    elif blocked == "firmware":
        monkeypatch.setattr(ws, "_inplace_upgrade_available", lambda _: False)
    else:
        state = ws._operation_state_for("remote")
        state.in_progress = True
        state.acquired_at = ws.time.monotonic()
    _, status = asyncio.run(submit())
    assert status == {"offline": 503, "firmware": 409, "busy": 409}[blocked]
    batch.apply.assert_not_awaited()


def test_empty_batch_is_a_successful_noop(batch):
    batch.items.clear()
    payload, status = asyncio.run(submit())
    assert status == 200
    assert payload["data"] == {"updated": [], "failed": [], "remaining": 0, "stoppedReason": None}
    batch.apply.assert_not_awaited()
    batch.system.set_standby_inhibitor.assert_not_awaited()
    assert not ws._operation_state_for("remote").in_progress


def test_timeout_reports_partial_results_and_releases_lock(batch, monkeypatch):
    monkeypatch.setattr(ws, "_UPDATE_OPERATION_TIMEOUT", 0.01)

    async def apply(item, *args, **kwargs):
        if item.driver_id == "second":
            await asyncio.Event().wait()
        return True

    batch.apply.side_effect = apply
    payload, status = asyncio.run(submit())
    assert status == 200
    assert [item["id"] for item in payload["data"]["updated"]] == ["first"]
    assert payload["data"]["remaining"] == 2
    assert payload["data"]["stoppedReason"]
    assert not ws._operation_state_for("remote").in_progress
    batch.refresh.assert_awaited_once_with("remote")


def test_unexpected_scan_failure_releases_lock(batch, monkeypatch):
    monkeypatch.setattr(ws, "_get_installed_integrations", AsyncMock(side_effect=RuntimeError("scan failed")))
    payload, status = asyncio.run(submit())
    assert status == 502
    assert payload["error"]["message"] == "scan failed"
    assert not ws._operation_state_for("remote").in_progress
