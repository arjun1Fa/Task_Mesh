"""Unit tests for Smart Auto-Pause battery policy and Focus Mode."""

import pytest
from httpx import ASGITransport, AsyncClient

from taskmesh.core.config import NodeConfig
from taskmesh.core.enums import NodeStatus
from taskmesh.node.agent import NodeAgent
from taskmesh.node.console_server import create_worker_console_app
from taskmesh.node.power_policy import BatteryReading, SmartAutoPauseController


def test_desktop_without_battery_stays_online():
    ctrl = SmartAutoPauseController()
    status = ctrl.evaluate(BatteryReading(has_battery=False))
    assert status == NodeStatus.ONLINE
    assert ctrl.low_battery_warning is False
    assert ctrl.pause_reasons == set()


def test_unplugged_above_warning_stays_online():
    ctrl = SmartAutoPauseController()
    status = ctrl.evaluate(BatteryReading(has_battery=True, percent=85.0, power_plugged=False))
    assert status == NodeStatus.ONLINE
    assert ctrl.low_battery_warning is False


def test_unplugged_warning_zone_stays_online_with_warning():
    ctrl = SmartAutoPauseController()
    # Default: warning <= 30%, pause <= 20%
    status = ctrl.evaluate(BatteryReading(has_battery=True, percent=25.0, power_plugged=False))
    assert status == NodeStatus.ONLINE
    assert ctrl.low_battery_warning is True
    assert "low_battery" not in ctrl.pause_reasons


def test_low_battery_pauses_and_uses_hysteresis():
    ctrl = SmartAutoPauseController()
    # Drops to 20% -> DRAINING
    assert ctrl.evaluate(BatteryReading(has_battery=True, percent=20.0, power_plugged=False)) == NodeStatus.DRAINING
    assert "low_battery" in ctrl.pause_reasons

    # Still unplugged at 23% (below resume=25%) -> stays DRAINING
    assert ctrl.evaluate(BatteryReading(has_battery=True, percent=23.0, power_plugged=False)) == NodeStatus.DRAINING

    # Charged to 31% -> auto-resumes ONLINE with warning cleared
    assert ctrl.evaluate(BatteryReading(has_battery=True, percent=31.0, power_plugged=False)) == NodeStatus.ONLINE
    assert "low_battery" not in ctrl.pause_reasons
    assert ctrl.low_battery_warning is False


def test_plugging_in_resumes_from_low_battery_but_keeps_focus_mode():
    ctrl = SmartAutoPauseController()
    ctrl.set_focus_mode(True)
    assert ctrl.evaluate(BatteryReading(has_battery=True, percent=8.0, power_plugged=False)) == NodeStatus.DRAINING
    assert ctrl.pause_reasons == {"focus_mode", "low_battery"}

    # Plugged in clears low_battery, but Focus Mode stays active!
    assert ctrl.evaluate(BatteryReading(has_battery=True, percent=8.0, power_plugged=True)) == NodeStatus.DRAINING
    assert ctrl.pause_reasons == {"focus_mode"}

    # Turning off Focus Mode resumes ONLINE
    assert ctrl.set_focus_mode(False) == NodeStatus.ONLINE
    assert ctrl.pause_reasons == set()


def test_optional_pause_on_unplugged_mode():
    ctrl = SmartAutoPauseController()
    ctrl.update_policy(pause_on_unplugged=True)
    assert ctrl.evaluate(BatteryReading(has_battery=True, percent=90.0, power_plugged=False)) == NodeStatus.DRAINING
    assert "unplugged" in ctrl.pause_reasons
    assert ctrl.evaluate(BatteryReading(has_battery=True, percent=90.0, power_plugged=True)) == NodeStatus.ONLINE


def test_invalid_policy_thresholds_rejected():
    ctrl = SmartAutoPauseController()
    with pytest.raises(ValueError):
        ctrl.update_policy(low_battery_threshold=30, resume_battery_threshold=20)
    with pytest.raises(ValueError):
        ctrl.update_policy(warning_battery_threshold=150)


@pytest.mark.asyncio
async def test_console_focus_mode_and_auto_pause_endpoints():
    agent = NodeAgent(NodeConfig(node_id="test-node", console_port=None))
    app = create_worker_console_app(agent)
    headers = {"X-Worker-Token": agent.console_token}

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://127.0.0.1") as client:
        # Enable Focus Mode
        r = await client.post("/api/worker/focus_mode", json={"enabled": True}, headers=headers)
        assert r.status_code == 200
        body = r.json()
        assert body["focus_mode"] is True
        assert body["status"] == "draining"
        assert "focus_mode" in body["pause_reasons"]

        # Update policy thresholds
        r2 = await client.post(
            "/api/worker/auto_pause",
            json={"warning_battery_threshold": 25, "low_battery_threshold": 15, "resume_battery_threshold": 30},
            headers=headers,
        )
        assert r2.status_code == 200
        assert r2.json()["policy"]["low_battery_threshold"] == 15

        # Toggle Focus Mode off
        r3 = await client.post("/api/worker/focus_mode", headers=headers)
        assert r3.status_code == 200
        assert r3.json()["focus_mode"] is False
        assert r3.json()["status"] == "online"

        # Unauthorized without token
        r4 = await client.post("/api/worker/focus_mode", json={"enabled": True})
        assert r4.status_code in (401, 403)
