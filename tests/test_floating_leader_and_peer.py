"""Tests for standby worker rejection, demotion disconnects, leader-following NodeAgent, and 3-peer failover."""

import asyncio
import json
import os
import subprocess
import sys
import tempfile
import httpx
import pytest
from starlette.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from taskmesh.cluster.peer import build_orchestrator_command, build_worker_command, parse_args
from taskmesh.core.config import NodeConfig, OrchestratorConfig
from taskmesh.core.enums import MessageType, NodeStatus
from taskmesh.core.models import NodeCapabilities, NodeProfile
from taskmesh.node.agent import NodeAgent, to_http_base_url, to_ws_nodes_url
from taskmesh.orchestrator.runtime import OrchestratorRuntime
from taskmesh.orchestrator.server import create_app
from taskmesh.persistence.repositories import MemoryTaskRepository
from taskmesh.protocol.messages import ProtocolMessage, RegisterNodePayload


def test_url_conversion_helpers():
    assert to_http_base_url("ws://10.0.0.1:8000/v1/ws/nodes") == "http://10.0.0.1:8000"
    assert to_http_base_url("wss://host.ts.net:8443/v1/ws/nodes/") == "https://host.ts.net:8443"
    assert to_http_base_url("http://10.0.0.2:8000/") == "http://10.0.0.2:8000"

    assert to_ws_nodes_url("http://10.0.0.1:8000/") == "ws://10.0.0.1:8000/v1/ws/nodes"
    assert to_ws_nodes_url("https://host.ts.net:8443") == "wss://host.ts.net:8443/v1/ws/nodes"
    assert to_ws_nodes_url("ws://10.0.0.2:8000/v1/ws/nodes") == "ws://10.0.0.2:8000/v1/ws/nodes"


def test_standby_orchestrator_rejects_worker_registration():
    cfg = OrchestratorConfig(
        standby_mode=True,
        primary_url="http://peer-0:8000",
        join_token="peer-secret",
    )
    app = create_app(config=cfg)
    client = TestClient(app)

    reg_msg = ProtocolMessage(
        message_type=MessageType.REGISTER_NODE,
        node_id="worker-1",
        payload=RegisterNodePayload(
            node_id="worker-1",
            token="peer-secret",
            capabilities=NodeCapabilities(cpu_cores=4, ram_total_mb=4096, ram_available_mb=2048),
        ).model_dump(mode="json"),
    )

    with client.websocket_connect("/v1/ws/nodes") as ws:
        ws.send_text(json.dumps(reg_msg.model_dump(mode="json")))
        raw_ack = ws.receive_text()
        ack = ProtocolMessage.model_validate(json.loads(raw_ack))
        assert ack.message_type == MessageType.REGISTER_ACK
        assert ack.payload["accepted"] is False
        assert "standby" in ack.payload["message"].lower()
        assert ack.payload["leader_url"] == "http://peer-0:8000"
        with pytest.raises(WebSocketDisconnect) as exc_info:
            ws.receive_text()
        assert exc_info.value.code == 1013

    # Verify worker was NOT registered
    nodes = client.get("/v1/nodes", headers={"Authorization": "Bearer peer-secret"}).json()
    assert len(nodes) == 0


@pytest.mark.asyncio
async def test_demote_to_standby_closes_worker_sockets():
    cfg = OrchestratorConfig(standby_mode=False, join_token="peer-secret")
    rt = OrchestratorRuntime(repository=MemoryTaskRepository(), config=cfg)

    closed_events = []

    class FakeWS:
        def __init__(self, name: str) -> None:
            self.name = name

        async def close(self, code: int = 1000, reason: str = "") -> None:
            closed_events.append((self.name, code, reason))

    ws1 = FakeWS("w1")
    ws2 = FakeWS("w2")
    await rt.registry.register(NodeProfile(id="w1", status=NodeStatus.ONLINE), ws1)
    await rt.registry.register(NodeProfile(id="w2", status=NodeStatus.ONLINE), ws2)
    assert await rt.registry.get_socket("w1") is ws1
    assert await rt.registry.get_socket("w2") is ws2

    await rt.demote_to_standby(new_leader_url="http://peer-1:8000", new_epoch=3)

    assert rt.config.standby_mode is True
    assert rt.epoch == 3
    assert rt.current_leader_url == "http://peer-1:8000"
    assert await rt.registry.get_socket("w1") is None
    assert await rt.registry.get_socket("w2") is None
    assert len(closed_events) == 2
    assert all(code == 1013 for _, code, _ in closed_events)


@pytest.mark.asyncio
async def test_node_agent_discovers_highest_epoch_primary_and_follows_failover():
    peer_urls = ["http://peer-0:8000", "http://peer-1:8000", "http://peer-2:8000"]
    cfg = NodeConfig(
        node_id="follower-1",
        orchestrator_urls=peer_urls,
        join_token="secret",
        enable_discovery=False,
    )
    agent = NodeAgent(config=cfg)

    state = {
        "http://peer-0:8000": {"role": "primary", "epoch": 2, "leader_url": "http://peer-0:8000"},
        "http://peer-1:8000": {"role": "standby", "epoch": 2, "leader_url": "http://peer-0:8000"},
        "http://peer-2:8000": {"role": "standby", "epoch": 2, "leader_url": "http://peer-0:8000"},
    }

    class FakeClient:
        async def get(self, url: str) -> httpx.Response:
            for base, info in state.items():
                if url == f"{base}/v1/cluster/leader":
                    return httpx.Response(200, json=info)
            raise httpx.ConnectError(f"Unreachable: {url}")

    # Initial discovery picks peer-0 (primary, epoch 2)
    ws_url = await agent._discover_active_leader_ws_url(client=FakeClient())
    assert ws_url == "ws://peer-0:8000/v1/ws/nodes"

    # Leadership moves: peer-1 becomes primary with higher epoch 3 while peer-0 is stale epoch 2
    state["http://peer-1:8000"] = {"role": "primary", "epoch": 3, "leader_url": "http://peer-1:8000"}
    state["http://peer-2:8000"] = {"role": "standby", "epoch": 3, "leader_url": "http://peer-1:8000"}
    ws_url_after = await agent._discover_active_leader_ws_url(client=FakeClient())
    assert ws_url_after == "ws://peer-1:8000/v1/ws/nodes"

    # During active election (no primary, no leader_url hint), returns None cleanly
    state["http://peer-0:8000"] = {"role": "standby", "epoch": 3, "leader_url": None}
    state["http://peer-1:8000"] = {"role": "standby", "epoch": 3, "leader_url": None}
    state["http://peer-2:8000"] = {"role": "standby", "epoch": 3, "leader_url": None}
    assert await agent._discover_active_leader_ws_url(client=FakeClient()) is None
    assert agent._last_discovery_saw_endpoint is True

    await agent.pool.shutdown()


def test_peer_launcher_command_builders():
    args = parse_args([
        "--peers", "http://100.64.0.1:8000,http://100.64.0.2:8000,http://100.64.0.3:8000",
        "--advertise-url", "http://100.64.0.2:8000",
        "--peer-id", "laptop-b",
        "--port", "8000",
        "--token", "my-secret",
        "--workers", "6",
        "--console-port", "8081",
        "--secure",
        "--local",
    ])
    orch_cmd = build_orchestrator_command(args, python_bin="python")
    worker_cmd = build_worker_command(args, python_bin="python")

    assert "taskmesh.orchestrator.main" in orch_cmd
    assert "--peers" in orch_cmd and "--advertise-url" in orch_cmd and "--secure" in orch_cmd
    assert "taskmesh.node.main" in worker_cmd
    assert "--orchestrator-urls" in worker_cmd and "--workers" in worker_cmd and "--local" in worker_cmd
    assert "laptop-b" in worker_cmd


@pytest.mark.asyncio
async def test_three_peer_cluster_election_failover_and_worker_reconnect():
    """End-to-end 3-peer OS-process test:
    1. Start 3 orchestrator peers (rank 0, 1, 2) + 1 leader-following worker.
    2. Rank 0 wins quorum election (epoch 2), worker auto-connects, Task 1 completes.
    3. Kill Rank 0.
    4. Rank 1 wins quorum election (epoch 3), worker auto-reconnects, Task 2 completes.
    """
    python_bin = sys.executable
    ports = [8510, 8511, 8512]
    peer_urls = [f"http://127.0.0.1:{p}" for p in ports]
    peers_arg = ",".join(peer_urls)
    token = "e2e-peer-token"
    headers = {"Authorization": f"Bearer {token}"}

    env = os.environ.copy()
    env["TASKMESH_ELECTION_INTERVAL"] = "0.4"
    env["TASKMESH_HEARTBEAT_INTERVAL"] = "0.3"
    env["TASKMESH_NODE_TIMEOUT"] = "1.5"

    tmp_dbs = [tempfile.NamedTemporaryFile(suffix=f"_p{i}.db", delete=False).name for i in range(3)]
    procs: list[tuple[str, subprocess.Popen]] = []

    try:
        # 1. Start 3 symmetric orchestrator peers
        for i, port in enumerate(ports):
            p = subprocess.Popen(
                [
                    python_bin, "-m", "taskmesh.orchestrator.main",
                    "--host", "127.0.0.1",
                    "--port", str(port),
                    "--peer-id", f"peer-{i}",
                    "--advertise-url", peer_urls[i],
                    "--peers", peers_arg,
                    "--token", token,
                    "--db", tmp_dbs[i],
                ],
                env=env,
            )
            procs.append((f"peer-{i}", p))

        # 2. Start leader-following worker
        p_worker = subprocess.Popen(
            [
                python_bin, "-m", "taskmesh.node.main",
                "--node-id", "floating-worker",
                "--orchestrator-urls", peers_arg,
                "--token", token,
                "--workers", "2",
                "--no-discovery",
                "--heartbeat-interval", "0.3",
            ],
            env=env,
        )
        procs.append(("worker", p_worker))

        async with httpx.AsyncClient(timeout=2.0, headers=headers) as client:
            # Wait for rank 0 to be elected Primary (epoch >= 2)
            leader_url = None
            for _ in range(45):
                try:
                    r = await client.get(f"{peer_urls[0]}/v1/cluster/leader")
                    if r.status_code == 200 and r.json().get("role") == "primary":
                        leader_url = peer_urls[0]
                        break
                except Exception:
                    pass
                await asyncio.sleep(0.3)
            assert leader_url == peer_urls[0], "Expected peer-0 to win initial quorum election"

            # Wait for worker to register with elected leader
            worker_online = False
            for _ in range(40):
                try:
                    r = await client.get(f"{leader_url}/v1/nodes/floating-worker")
                    if r.status_code == 200 and r.json().get("status") == "online":
                        worker_online = True
                        break
                except Exception:
                    pass
                await asyncio.sleep(0.3)
            assert worker_online, "Worker failed to auto-connect to initial leader"

            # Submit Task 1 on leader
            t1_resp = await client.post(
                f"{leader_url}/v1/tasks",
                json={"task_type": "echo", "payload": {"msg": "before-failover"}},
            )
            assert t1_resp.status_code == 201
            t1_id = t1_resp.json()["id"]

            t1_done = False
            for _ in range(30):
                r = await client.get(f"{leader_url}/v1/tasks/{t1_id}")
                if r.status_code == 200 and r.json().get("status") == "completed":
                    t1_done = True
                    break
                await asyncio.sleep(0.25)
            assert t1_done, "Task 1 did not complete on initial leader"

            # 3. Kill peer-0!
            procs[0][1].kill()

            # 4. Wait for peer-1 to be elected Primary with higher epoch (>= 3)
            new_leader_url = None
            for _ in range(45):
                try:
                    r = await client.get(f"{peer_urls[1]}/v1/cluster/leader")
                    if r.status_code == 200:
                        info = r.json()
                        if info.get("role") == "primary" and info.get("epoch", 0) >= 3:
                            new_leader_url = peer_urls[1]
                            break
                except Exception:
                    pass
                await asyncio.sleep(0.3)
            assert new_leader_url == peer_urls[1], "Expected peer-1 to win failover election"

            # Wait for worker to automatically reconnect to new leader
            reconnected = False
            for _ in range(50):
                try:
                    r = await client.get(f"{new_leader_url}/v1/nodes/floating-worker")
                    if r.status_code == 200 and r.json().get("status") == "online":
                        reconnected = True
                        break
                except Exception:
                    pass
                await asyncio.sleep(0.3)
            assert reconnected, "Worker failed to auto-reconnect to new leader peer-1"

            # Submit Task 2 on new leader
            t2_resp = await client.post(
                f"{new_leader_url}/v1/tasks",
                json={"task_type": "echo", "payload": {"msg": "after-failover"}},
            )
            assert t2_resp.status_code == 201
            t2_id = t2_resp.json()["id"]

            t2_done = False
            for _ in range(30):
                r = await client.get(f"{new_leader_url}/v1/tasks/{t2_id}")
                if r.status_code == 200 and r.json().get("status") == "completed":
                    t2_done = True
                    break
                await asyncio.sleep(0.25)
            assert t2_done, "Task 2 did not complete after failover"

    finally:
        for _, p in reversed(procs):
            try:
                p.terminate()
                p.wait(timeout=2.0)
            except Exception:
                try:
                    p.kill()
                except Exception:
                    pass
        for db in tmp_dbs:
            try:
                os.remove(db)
            except OSError:
                pass
