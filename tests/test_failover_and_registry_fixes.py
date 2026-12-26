"""Regression tests for registry atomic updates, WS reconnect race, standby promotion, and honest fallbacks."""

import asyncio
from datetime import timedelta
from unittest.mock import MagicMock, patch
import cv2
import numpy as np
import pytest

from taskmesh.cluster.registry import NodeRegistry
from taskmesh.core.config import NodeConfig, OrchestratorConfig
from taskmesh.core.enums import MessageType, NodeStatus, TaskStatus
from taskmesh.core.models import NodeProfile, TaskCreate, utc_now
from taskmesh.handlers.ai_inference import image_inference_handler
from taskmesh.node.agent import NodeAgent
from taskmesh.node.hardware import collect_telemetry
from taskmesh.orchestrator.runtime import OrchestratorRuntime
from taskmesh.persistence.repositories import MemoryTaskRepository
from taskmesh.protocol.messages import ProtocolMessage


@pytest.mark.asyncio
async def test_registry_record_task_outcome_persists():
    registry = NodeRegistry()
    ws = object()
    profile = NodeProfile(id="node-1", base_score=1.5, performance_multiplier=1.0)
    await registry.register(profile, ws)

    updated = await registry.record_task_outcome("node-1", success=True, performance_multiplier=1.75)
    assert updated is not None
    assert updated.total_completed == 1
    assert updated.total_failed == 0
    assert updated.performance_multiplier == pytest.approx(1.75)

    # Verify persisted on subsequent detached get_node() reads
    fetched = await registry.get_node("node-1")
    assert fetched is not None
    assert fetched.total_completed == 1
    assert fetched.total_failed == 0
    assert fetched.performance_multiplier == pytest.approx(1.75)

    # Record a failure without changing multiplier
    updated2 = await registry.record_task_outcome("node-1", success=False)
    assert updated2 is not None
    assert updated2.total_completed == 1
    assert updated2.total_failed == 1
    assert updated2.performance_multiplier == pytest.approx(1.75)

    # Unknown node returns None
    assert await registry.record_task_outcome("missing-node", success=True) is None


@pytest.mark.asyncio
async def test_registry_mark_offline_expected_ws_prevents_stale_disconnect():
    registry = NodeRegistry()
    old_ws = object()
    new_ws = object()
    await registry.register(NodeProfile(id="node-race"), old_ws)

    # Simulate node reconnecting with a new WebSocket before old disconnect handler runs
    await registry.set_socket("node-race", new_ws)

    did_transition = await registry.mark_offline("node-race", expected_ws=old_ws)
    assert did_transition is False
    node = await registry.get_node("node-race")
    assert node is not None
    assert node.status == NodeStatus.ONLINE
    assert await registry.get_socket("node-race") is new_ws

    # Disconnect matching the active socket transitions offline once
    assert await registry.mark_offline("node-race", expected_ws=new_ws) is True
    node_after = await registry.get_node("node-race")
    assert node_after is not None
    assert node_after.status == NodeStatus.OFFLINE
    assert await registry.get_socket("node-race") is None

    # Repeat call returns False (already offline)
    assert await registry.mark_offline("node-race", expected_ws=new_ws) is False


@pytest.mark.asyncio
async def test_promote_to_primary_cancels_old_standby_task():
    repo = MemoryTaskRepository()
    cfg = OrchestratorConfig(standby_mode=True)
    standby = OrchestratorRuntime(repository=repo, config=cfg)
    standby.is_running = True

    old_task = asyncio.create_task(asyncio.sleep(60), name="standby_replicator")
    standby._background_tasks = [old_task]

    await standby.promote_to_primary()
    await asyncio.sleep(0)

    assert standby.config.standby_mode is False
    assert old_task.cancelled()
    assert len(standby._background_tasks) == 4
    await standby.stop()


@pytest.mark.asyncio
async def test_delayed_task_cancelled_is_not_resurrected():
    repo = MemoryTaskRepository()
    rt = OrchestratorRuntime(repository=repo, config=OrchestratorConfig())
    rt.is_running = True

    future_time = utc_now() + timedelta(seconds=0.05)
    task = await rt.submit_task(TaskCreate(task_type="echo", payload={"msg": "cancel me"}, scheduled_at=future_time))
    assert task.status == TaskStatus.SCHEDULED

    await rt.cancel_task(task.id)
    cancelled = await repo.get(task.id)
    assert cancelled is not None and cancelled.status == TaskStatus.CANCELLED

    # Run delayed scheduler briefly past due time
    loop_task = asyncio.create_task(rt._delayed_tasks_loop())
    await asyncio.sleep(0.7)
    rt.is_running = False
    loop_task.cancel()
    try:
        await loop_task
    except asyncio.CancelledError:
        pass

    final = await repo.get(task.id)
    assert final is not None
    assert final.status == TaskStatus.CANCELLED
    assert rt.queue.qsize() == 0


@pytest.mark.asyncio
async def test_node_agent_pong_updates_rtt_and_uses_active_url():
    cfg = NodeConfig(
        node_id="node-rtt",
        orchestrator_url="ws://primary:8000/v1/ws/nodes",
        standby_url="ws://standby:8001/v1/ws/nodes",
        enable_discovery=False,
    )
    agent = NodeAgent(config=cfg)
    assert agent.rtt_ms_ewma == 0.0

    sent_ts = (utc_now() - timedelta(milliseconds=25)).isoformat()
    pong_msg = ProtocolMessage(
        message_type=MessageType.PONG,
        node_id="orchestrator",
        payload={"orig_timestamp": sent_ts},
    )
    await agent._handle_message(pong_msg)
    assert agent.rtt_ms_ewma > 0.0

    # Verify artifact upload targets currently active standby URL, not hardcoded primary
    agent._active_orchestrator_url = "ws://standby:8001/v1/ws/nodes"
    captured = {}

    class DummyResp:
        status = 200
        def __enter__(self): return self
        def __exit__(self, *args): pass

    def fake_urlopen(req, timeout=10):
        captured["url"] = req.full_url
        return DummyResp()

    with patch("urllib.request.urlopen", side_effect=fake_urlopen):
        await agent._upload_annotated_artifact("task_123", "art_out_123", b"jpegbytes")

    assert captured["url"] == "http://standby:8001/v1/tasks/task_123/artifacts/annotated-image"
    await agent.pool.shutdown()


def test_ai_inference_raises_when_yolo_unavailable():
    img = np.zeros((64, 64, 3), dtype=np.uint8)
    ok, buf = cv2.imencode(".jpg", img)
    assert ok

    fake_prov = MagicMock()
    fake_prov.cache_dir = "/tmp/models"
    fake_prov.verify_and_load.return_value = (False, None, {"error": "weights missing"})

    with patch("taskmesh.node.model_provisioner.get_model_provisioner", return_value=fake_prov):
        with pytest.raises(RuntimeError, match="failed to load"):
            image_inference_handler({"model": "yolov8n"}, binary_payload=buf.tobytes())


def test_hardware_telemetry_does_not_fake_rtt():
    telem = collect_telemetry(node_id="n1", active_tasks=0, queued_tasks=0, rtt_ms_ewma=0.0)
    assert telem.network_latency_ms == 0.0

    telem2 = collect_telemetry(node_id="n1", active_tasks=0, queued_tasks=0, rtt_ms_ewma=12.5)
    assert telem2.network_latency_ms == 12.5
