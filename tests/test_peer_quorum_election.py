"""Unit & integration tests for symmetric 3-peer quorum-based leader election and epoch fencing."""

import asyncio
from datetime import timedelta
from typing import Dict
import httpx
import pytest

from taskmesh.core.config import OrchestratorConfig
from taskmesh.core.enums import TaskStatus
from taskmesh.core.models import Task, TaskCreate, utc_now
from taskmesh.orchestrator.runtime import OrchestratorRuntime
from taskmesh.orchestrator.server import create_app
from taskmesh.persistence.repositories import MemoryTaskRepository


PEERS = [
    "http://peer-0:8000",
    "http://peer-1:8000",
    "http://peer-2:8000",
]


class MockPeerClient:
    """Routes HTTP requests in-memory to simulated OrchestratorRuntime peers."""

    def __init__(self, peers: Dict[str, OrchestratorRuntime], reachable: Dict[str, set[str]], caller_url: str) -> None:
        self.peers = peers
        self.reachable = reachable
        self.caller_url = caller_url

    async def get(self, url: str) -> httpx.Response:
        for base, rt in self.peers.items():
            if url.startswith(base):
                if base not in self.reachable.get(self.caller_url, set()):
                    raise httpx.ConnectError(f"Unreachable peer: {base}")
                path = url[len(base):]
                if path == "/v1/cluster/leader":
                    return httpx.Response(200, json=rt.get_leader_info())
                if path == "/v1/standby/snapshot":
                    snap = await rt.create_snapshot()
                    return httpx.Response(200, json=snap)
                return httpx.Response(404, json={"detail": "not found"})
        raise httpx.ConnectError(f"Unknown host: {url}")


def make_peer(url: str, peer_id: str, standby_mode: bool = True) -> OrchestratorRuntime:
    cfg = OrchestratorConfig(
        peer_id=peer_id,
        advertise_url=url,
        peer_urls=list(PEERS),
        standby_mode=standby_mode,
        election_interval_seconds=0.05,
        join_token="cluster-secret",
    )
    return OrchestratorRuntime(repository=MemoryTaskRepository(), config=cfg)


@pytest.mark.asyncio
async def test_initial_election_elects_rank_0_with_quorum():
    peers = {u: make_peer(u, f"p{i}") for i, u in enumerate(PEERS)}
    reachable = {u: set(PEERS) - {u} for u in PEERS}
    clients = {u: MockPeerClient(peers, reachable, u) for u in PEERS}

    # Round 1: no primary yet, _no_leader_count = 1 (needs 2 consecutive checks)
    for u in PEERS:
        await peers[u]._run_election_tick(clients[u])
    assert all(rt.config.standby_mode for rt in peers.values())

    # Round 2: rank 0 (index 0) sees quorum (3/3 >= 2) and promotes with epoch=2
    for u in PEERS:
        await peers[u]._run_election_tick(clients[u])

    assert peers[PEERS[0]].config.standby_mode is False
    assert peers[PEERS[0]].epoch == 2
    assert peers[PEERS[1]].config.standby_mode is True
    assert peers[PEERS[2]].config.standby_mode is True

    # Round 3: rank 1 & rank 2 discover rank 0 as leader and adopt epoch 2
    await peers[PEERS[1]]._run_election_tick(clients[PEERS[1]])
    await peers[PEERS[2]]._run_election_tick(clients[PEERS[2]])
    assert peers[PEERS[1]].current_leader_url == PEERS[0]
    assert peers[PEERS[1]].epoch == 2
    assert peers[PEERS[2]].current_leader_url == PEERS[0]
    assert peers[PEERS[2]].epoch == 2

    for rt in peers.values():
        await rt.stop()


@pytest.mark.asyncio
async def test_failover_promotes_rank_1_with_higher_epoch():
    peers = {u: make_peer(u, f"p{i}") for i, u in enumerate(PEERS)}
    # Simulate peer-0 dead/unreachable; peer-1 and peer-2 can reach each other (quorum 2/3)
    reachable = {
        PEERS[0]: set(),
        PEERS[1]: {PEERS[2]},
        PEERS[2]: {PEERS[1]},
    }
    clients = {u: MockPeerClient(peers, reachable, u) for u in PEERS}
    peers[PEERS[0]].config.standby_mode = False
    peers[PEERS[0]].epoch = 2
    peers[PEERS[1]].epoch = 2
    peers[PEERS[2]].epoch = 2

    for _ in range(2):
        await peers[PEERS[1]]._run_election_tick(clients[PEERS[1]])
        await peers[PEERS[2]]._run_election_tick(clients[PEERS[2]])

    assert peers[PEERS[1]].config.standby_mode is False
    assert peers[PEERS[1]].epoch == 3
    assert peers[PEERS[2]].config.standby_mode is True

    await peers[PEERS[2]]._run_election_tick(clients[PEERS[2]])
    assert peers[PEERS[2]].current_leader_url == PEERS[1]
    assert peers[PEERS[2]].epoch == 3

    for rt in peers.values():
        await rt.stop()


@pytest.mark.asyncio
async def test_split_brain_prevention_demotes_isolated_primary():
    p0 = make_peer(PEERS[0], "p0", standby_mode=False)
    p0.epoch = 2
    p0.is_running = True
    dummy_bg = asyncio.create_task(asyncio.sleep(60), name="dispatcher")
    p0._background_tasks = [dummy_bg]

    # Simulate total network isolation: sees 0 other peers -> reachable=1 < quorum=2
    peers = {PEERS[0]: p0}
    reachable = {PEERS[0]: set()}
    client = MockPeerClient(peers, reachable, PEERS[0])

    # Check 1: still primary (streak 1/2)
    await p0._run_election_tick(client)
    assert p0.config.standby_mode is False
    assert p0.has_quorum() is False

    # Check 2: demotes cleanly to standby and cancels primary loop(s)
    await p0._run_election_tick(client)
    await asyncio.sleep(0)
    assert p0.config.standby_mode is True
    assert dummy_bg.cancelled()
    assert len(p0._background_tasks) == 0

    await p0.stop()


@pytest.mark.asyncio
async def test_partition_heal_lower_epoch_primary_steps_down_and_syncs():
    peers = {u: make_peer(u, f"p{i}") for i, u in enumerate(PEERS)}
    old_p0 = peers[PEERS[0]]
    new_p1 = peers[PEERS[1]]

    # Old leader stuck at epoch 2; new leader elected at epoch 3 with a task
    old_p0.config.standby_mode = False
    old_p0.epoch = 2
    new_p1.config.standby_mode = False
    new_p1.epoch = 3
    new_task = await new_p1.submit_task(TaskCreate(task_type="echo", payload={"msg": "after-failover"}))

    reachable = {
        PEERS[0]: {PEERS[1], PEERS[2]},
        PEERS[1]: {PEERS[0], PEERS[2]},
        PEERS[2]: {PEERS[0], PEERS[1]},
    }
    clients = {u: MockPeerClient(peers, reachable, u) for u in PEERS}

    # Tick 1: old primary sees epoch 3 primary -> demotes immediately
    await old_p0._run_election_tick(clients[PEERS[0]])
    assert old_p0.config.standby_mode is True
    assert old_p0.epoch == 3
    assert old_p0.current_leader_url == PEERS[1]

    # Tick 2: now standby -> syncs snapshot from new leader
    await old_p0._run_election_tick(clients[PEERS[0]])
    synced = await old_p0.repo.get(new_task.id)
    assert synced is not None
    assert synced.id == new_task.id

    # New leader stays primary
    await new_p1._run_election_tick(clients[PEERS[1]])
    assert new_p1.config.standby_mode is False
    assert new_p1.epoch == 3

    for rt in peers.values():
        await rt.stop()


@pytest.mark.asyncio
async def test_dlq_scheduled_and_retrying_survive_snapshot_and_promotion():
    primary = make_peer(PEERS[0], "p0", standby_mode=False)
    primary.epoch = 4

    # 1. DLQ task
    t_dlq = Task(task_type="log", payload={"msg": "dead"}, status=TaskStatus.RETRYING, retry_count=3)
    await primary.dlq.add(t_dlq, final_error="max retries reached")
    await primary.repo.save(t_dlq)

    # 2. RETRYING task
    t_retry = Task(task_type="echo", payload={"msg": "retry"}, status=TaskStatus.RETRYING, retry_count=1)
    await primary.repo.save(t_retry)

    # 3. Future SCHEDULED task
    t_sched = Task(
        task_type="echo",
        payload={"msg": "later"},
        status=TaskStatus.SCHEDULED,
        scheduled_at=utc_now() + timedelta(seconds=30),
    )
    await primary.repo.save(t_sched)

    snapshot = await primary.create_snapshot()
    assert snapshot["epoch"] == 4
    assert len(snapshot["dlq_items"]) == 1

    # Restore onto standby and promote
    standby = make_peer(PEERS[1], "p1", standby_mode=True)
    await standby.apply_snapshot(snapshot)
    assert standby.epoch == 4
    dlq_item = await standby.dlq.get_item(t_dlq.id)
    assert dlq_item is not None
    assert dlq_item.final_error == "max retries reached"

    await standby.promote_to_primary()
    assert standby.config.standby_mode is False

    # RETRYING task was recovered into queue as PENDING
    queued = await standby.queue.dequeue(timeout_seconds=0.1)
    assert queued is not None
    assert queued.id == t_retry.id
    assert queued.status == TaskStatus.PENDING

    # Future SCHEDULED task was restored into _delayed_tasks
    delayed_ids = [t.id for t in standby._delayed_tasks]
    assert t_sched.id in delayed_ids

    await primary.stop()
    await standby.stop()


@pytest.mark.asyncio
async def test_cluster_leader_and_standby_status_endpoints():
    cfg = OrchestratorConfig(
        peer_id="p0",
        advertise_url="http://peer-0:8000/",
        peer_urls=["http://peer-0:8000/", "http://peer-1:8000/", "http://peer-2:8000/"],
        join_token="secret-xyz",
    )
    assert cfg.standby_mode is True
    assert cfg.advertise_url == "http://peer-0:8000"
    assert cfg.peer_urls == PEERS

    app = create_app(config=cfg)
    transport = httpx.ASGITransport(app=app)
    headers = {"Authorization": "Bearer secret-xyz"}
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        # Unauthenticated rejected
        assert (await client.get("/v1/cluster/leader")).status_code == 401

        leader_resp = await client.get("/v1/cluster/leader", headers=headers)
        assert leader_resp.status_code == 200
        leader = leader_resp.json()
        assert leader["role"] == "standby"
        assert leader["standby_mode"] is True
        assert leader["epoch"] == 1
        assert leader["quorum_size"] == 2
        assert leader["peer_urls"] == PEERS
        assert leader["has_quorum"] is False

        status_resp = await client.get("/v1/standby/status", headers=headers)
        assert status_resp.status_code == 200
        st = status_resp.json()
        for key in (
            "standby_mode",
            "primary_url",
            "snapshot_interval_seconds",
            "epoch",
            "leader_url",
            "peer_urls",
            "quorum_size",
            "has_quorum",
        ):
            assert key in st
