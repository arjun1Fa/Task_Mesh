"""Node Agent for distributed compute workers."""

import asyncio
from collections import deque
from datetime import datetime, timezone
import json
import logging
import secrets
from typing import Any, Optional
import websockets

from taskmesh.core.config import NodeConfig
from taskmesh.core.enums import MessageType, NodeStatus, TaskStatus
from taskmesh.core.models import BinaryPayloadMeta, CheckpointData, TaskResult, utc_now
from taskmesh.discovery.broadcast import NodeDiscoveryAdvertiser
from taskmesh.handlers.ai_inference import image_inference_handler
from taskmesh.handlers.builtin import (
    benchmark_handler,
    cpu_test_handler,
    echo_handler,
    log_handler,
    matrix_multiply_handler,
    sleep_handler,
)
from taskmesh.node.hardware import collect_telemetry, profile_hardware
from taskmesh.node.power_policy import SmartAutoPauseController
from taskmesh.node.worker_pool import WorkerPool
from taskmesh.security.hmac_auth import SecurityManager
from taskmesh.transport.binary_protocol import parse_binary_chunk_frame
from taskmesh.transport.payload_store import ChunkAssembler
from taskmesh.protocol.messages import (
    HeartbeatPayload,
    ProtocolMessage,
    RegisterAckPayload,
    RegisterNodePayload,
    TaskAcceptedPayload,
    TaskAssignmentPayload,
    TaskCheckpointPayload,
    TaskCompletedPayload,
    TaskFailedPayload,
    TaskProgressPayload,
    TaskRejectedPayload,
    TaskStartedPayload,
    TelemetryPayload,
)

logger = logging.getLogger("taskmesh.node")


def to_http_base_url(url: str) -> str:
    """Converts a ws(s):// or http(s):// orchestrator URL to its HTTP base URL."""
    base = url.strip().rstrip("/")
    if base.startswith("ws://"):
        base = "http://" + base[5:]
    elif base.startswith("wss://"):
        base = "https://" + base[6:]
    if "/v1/ws" in base:
        base = base.split("/v1/ws")[0]
    return base.rstrip("/")


def to_ws_nodes_url(url: str) -> str:
    """Converts an http(s):// or ws(s):// orchestrator URL to its /v1/ws/nodes URL."""
    base = url.strip().rstrip("/")
    if base.startswith("http://"):
        base = "ws://" + base[7:]
    elif base.startswith("https://"):
        base = "wss://" + base[8:]
    if not base.endswith("/v1/ws/nodes"):
        if "/v1/ws" in base:
            base = base.split("/v1/ws")[0]
        base = base.rstrip("/") + "/v1/ws/nodes"
    return base


class NodeAgent:
    """TaskMesh compute node agent communicating over WebSocket with Orchestrator."""

    def __init__(self, config: Optional[NodeConfig] = None) -> None:
        self.config = config or NodeConfig()
        self.node_id = self.config.node_id
        self.pool = WorkerPool(concurrency=self.config.worker_concurrency)
        self.status = NodeStatus.ONLINE
        self.auto_pause = SmartAutoPauseController()
        self.is_running = False
        self._ws: Optional[websockets.WebSocketClientProtocol] = None
        self._active_orchestrator_url: Optional[str] = None
        self._last_discovery_saw_endpoint: bool = False
        self._seq_num = 0
        self.security = SecurityManager(secret_key=self.config.join_token, secure_mode=self.config.secure_mode)

        # Binary chunk assembly and wireless state
        self.chunk_assembler = ChunkAssembler(max_payload_size_bytes=self.config.max_payload_size_bytes)
        self._binary_payloads: dict[str, bytes] = {}
        self._payload_events: dict[str, asyncio.Event] = {}
        self.rtt_ms_ewma: float = 0.0
        self.upload_mbps_ewma: float = 0.0
        self.download_mbps_ewma: float = 0.0
        self.advertiser: Optional[NodeDiscoveryAdvertiser] = None

        # Worker Console State & Telemetry History
        self.console_token: str = secrets.token_hex(24)
        self.console_status: str = "running" if self.config.console_port else "disabled"
        self._console_server: Optional[Any] = None
        self._task_history: deque = deque(maxlen=100)
        self._logs_buffer: deque = deque(maxlen=200)

        # Attach logging handler to capture node agent logs for the console UI
        class BufferLogHandler(logging.Handler):
            def __init__(self, target_buffer: deque):
                super().__init__()
                self.target_buffer = target_buffer

            def emit(self, record: logging.LogRecord):
                try:
                    self.target_buffer.append({
                        "timestamp": utc_now().isoformat(),
                        "severity": record.levelname,
                        "source": record.name,
                        "message": self.format(record),
                    })
                except Exception:
                    pass

        self._log_handler = BufferLogHandler(self._logs_buffer)
        self._log_handler.setFormatter(logging.Formatter("%(message)s"))
        logging.getLogger("taskmesh").addHandler(self._log_handler)
        self._tasks_completed_count: int = 0
        self._tasks_failed_count: int = 0
        self._paused_assignments: bool = False
        self._maintenance_mode: bool = False
        self._console_task: Optional[asyncio.Task] = None

        # Register default handlers
        self.pool.register_handler("log", log_handler)
        self.pool.register_handler("sleep", sleep_handler)
        self.pool.register_handler("echo", echo_handler)
        self.pool.register_handler("cpu_test", cpu_test_handler)
        self.pool.register_handler("matrix_multiply", matrix_multiply_handler)
        self.pool.register_handler("benchmark", benchmark_handler)
        self.pool.register_handler("image_inference", image_inference_handler)

        tags = [t.strip() for t in self.config.tags.split(",") if t.strip()]
        self.capabilities = profile_hardware(
            supported_handlers=self.pool.get_supported_handlers(),
            tags=tags,
            ip_address=self.config.lan_ip,
            is_local=self.config.is_local,
            port=self.config.lan_port or 8000,
        )

        # AI Model Provisioning & Capability Verification
        self._artifacts: dict[str, bytes] = {}
        from taskmesh.node.model_provisioner import get_model_provisioner
        self.model_provisioner = get_model_provisioner(
            cache_dir=getattr(self.config, "model_cache_dir", None)
        )
        is_cached = self.model_provisioner.is_model_cached("yolov8n")
        backend = "cuda:0" if self.capabilities.has_gpu else "cpu"
        gpu_name = self.capabilities.gpu_name
        gpu_vram = self.capabilities.gpu_vram_mb
        if is_cached:
            self.capabilities.supported_models = ["yolov8n"]
            self.capabilities.inference_backend = backend
            self.capabilities.model_readiness = {
                "yolov8n": {
                    "available": True,
                    "loadable": True,
                    "backend": backend,
                    "gpu_name": gpu_name,
                    "gpu_vram_mb": gpu_vram,
                    "version": "8.4.33",
                    "weights_path": self.model_provisioner.get_model_path("yolov8n"),
                }
            }
        else:
            self.capabilities.supported_models = []
            self.capabilities.model_readiness = {
                "yolov8n": {
                    "available": False,
                    "loadable": False,
                    "backend": backend,
                    "error": "Model weights missing from local cache",
                }
            }
            if "image_inference" in self.capabilities.supported_handlers:
                self.capabilities.supported_handlers.remove("image_inference")


    async def _discover_active_leader_ws_url(self, client: Optional[Any] = None) -> Optional[str]:
        """Probes candidate orchestrator peers to find the active Primary's WS URL."""
        candidates = list(self.config.orchestrator_urls) if self.config.orchestrator_urls else [
            self.config.orchestrator_url
        ]
        if not self.config.orchestrator_urls and self.config.standby_url and self.config.standby_url not in candidates:
            candidates.append(self.config.standby_url)

        http_bases: list[str] = []
        for c in candidates:
            b = to_http_base_url(c)
            if b and b not in http_bases:
                http_bases.append(b)

        async def _probe_with(http_client: Any) -> Optional[str]:
            async def _probe_one(base: str) -> Optional[tuple[str, dict]]:
                try:
                    resp = await http_client.get(f"{base}/v1/cluster/leader")
                    if resp.status_code == 200:
                        return (base, resp.json())
                except Exception:
                    return None
                return None

            results = await asyncio.gather(*[_probe_one(b) for b in http_bases], return_exceptions=True)
            saw_endpoint = False
            primaries: list[tuple[int, str]] = []
            hinted: list[tuple[int, str]] = []

            for r in results:
                if not isinstance(r, tuple) or len(r) != 2:
                    continue
                base, info = r
                if not isinstance(info, dict):
                    continue
                saw_endpoint = True
                epoch = int(info.get("epoch", 0))
                if info.get("role") == "primary":
                    leader_http = info.get("leader_url") or info.get("advertise_url") or base
                    primaries.append((epoch, to_ws_nodes_url(leader_http)))
                elif info.get("leader_url"):
                    hinted.append((epoch, to_ws_nodes_url(str(info["leader_url"]))))

            self._last_discovery_saw_endpoint = saw_endpoint
            if primaries:
                _, winner_ws = max(primaries, key=lambda item: item[0])
                return winner_ws
            if hinted:
                _, hint_ws = max(hinted, key=lambda item: item[0])
                return hint_ws
            return None

        if client is not None:
            return await _probe_with(client)

        import httpx
        headers = {"Authorization": f"Bearer {self.config.join_token}"}
        async with httpx.AsyncClient(timeout=1.5, headers=headers) as http_client:
            return await _probe_with(http_client)

    async def start(self) -> None:
        self.is_running = True
        if self.config.enable_discovery:
            self.advertiser = NodeDiscoveryAdvertiser(
                node_id=self.node_id,
                capabilities=self.capabilities,
                port=self.config.discovery_port,
                ws_port=self.config.lan_port or 8000,
                orchestrator_url=self.config.orchestrator_url,
                lan_ip=self.config.lan_ip,
            )
            await self.advertiser.start()

        # Start optional embedded Worker Agent Console
        if self.config.console_port:
            from taskmesh.node.console_server import start_console_server
            self._console_task = asyncio.create_task(
                start_console_server(self, self.config.console_port, host=self.config.console_host),
                name="worker_console_server",
            )

        use_leader_discovery = len(self.config.orchestrator_urls) > 0
        if use_leader_discovery:
            urls = [to_ws_nodes_url(u) for u in self.config.orchestrator_urls]
        else:
            urls = [self.config.orchestrator_url]
            if self.config.standby_url and self.config.standby_url not in urls:
                urls.append(self.config.standby_url)
        url_idx = 0
        logger.info(
            f"Starting TaskMesh Node Agent [{self.node_id}] targeting {urls} "
            f"(leader_discovery={use_leader_discovery})"
        )

        while self.is_running:
            if use_leader_discovery:
                discovered_url = await self._discover_active_leader_ws_url()
                if discovered_url:
                    target_url = discovered_url
                elif self._last_discovery_saw_endpoint:
                    logger.info("No active Primary elected yet (election in progress); retrying in 1.0s...")
                    await asyncio.sleep(1.0)
                    continue
                else:
                    # Legacy fallback when peers do not expose /v1/cluster/leader
                    target_url = urls[url_idx % len(urls)]
            else:
                target_url = urls[url_idx % len(urls)]

            try:
                async with websockets.connect(target_url) as ws:
                    self._ws = ws
                    self._active_orchestrator_url = target_url
                    logger.info(f"Connected to orchestrator at {target_url}")

                    # 1. Register with orchestrator
                    registered = await self._register()
                    if not registered:
                        logger.error("Node registration rejected, retrying in 1.0s...")
                        self._active_orchestrator_url = None
                        url_idx += 1
                        await asyncio.sleep(1.0)
                        continue

                    # 2. Run concurrent heartbeat, telemetry, and message receiver loops
                    hb_task = asyncio.create_task(self._heartbeat_loop())
                    telem_task = asyncio.create_task(self._telemetry_loop())
                    msg_task = asyncio.create_task(self._listen_loop())
                    power_task = asyncio.create_task(self._power_monitor_loop())

                    done, pending = await asyncio.wait(
                        [hb_task, telem_task, msg_task, power_task],
                        return_when=asyncio.FIRST_EXCEPTION
                    )
                    for task in pending:
                        task.cancel()
                    self._ws = None
                    self._active_orchestrator_url = None

            except (websockets.ConnectionClosed, OSError) as e:
                logger.warning(f"Connection to {target_url} lost ({e}), attempting reconnection...")
                self._ws = None
                self._active_orchestrator_url = None
                url_idx += 1
                await asyncio.sleep(1.0)
            except Exception as e:
                logger.error(f"Unexpected error in agent loop targeting {target_url}: {e}", exc_info=True)
                self._ws = None
                self._active_orchestrator_url = None
                url_idx += 1
                await asyncio.sleep(1.0)

    async def stop(self) -> None:
        self.is_running = False
        self.status = NodeStatus.OFFLINE
        if self._console_task and not self._console_task.done():
            self._console_task.cancel()
        if self.advertiser:
            await self.advertiser.stop()
        if self._ws:
            await self._ws.close()
        await self.pool.shutdown()
        logger.info(f"Node Agent [{self.node_id}] stopped cleanly")

    async def _send(self, msg_type: MessageType, payload_dict: dict) -> None:
        if not self._ws:
            return
        self._seq_num += 1
        envelope = ProtocolMessage(
            message_type=msg_type,
            node_id=self.node_id,
            sequence_number=self._seq_num,
            payload=payload_dict,
        )
        self.security.sign(envelope)
        data = json.dumps(envelope.model_dump(mode="json"))
        await self._ws.send(data)

    async def _register(self) -> bool:
        reg_payload = RegisterNodePayload(
            node_id=self.node_id,
            token=self.config.join_token,
            capabilities=self.capabilities,
        )
        await self._send(MessageType.REGISTER_NODE, reg_payload.model_dump(mode="json"))

        # Await RegisterAck response
        raw_resp = await self._ws.recv()
        msg = ProtocolMessage.model_validate(json.loads(raw_resp))
        if msg.message_type == MessageType.REGISTER_ACK:
            ack = RegisterAckPayload.model_validate(msg.payload)
            if ack.accepted:
                logger.info(f"Node successfully registered: {ack.message}")
                return True
        return False

    def apply_power_policy(self, battery: Optional[Any] = None) -> NodeStatus:
        """Evaluates Smart Auto-Pause and updates self.status unless in maintenance."""
        desired = self.auto_pause.evaluate(battery)
        if getattr(self, "_maintenance_mode", False):
            return self.status
        if self.status != desired:
            prev = self.status
            self.status = desired
            reasons = sorted(self.auto_pause.pause_reasons)
            if desired == NodeStatus.DRAINING:
                logger.warning(f"Worker [{self.node_id}] auto-paused ({prev.value} -> draining), reasons={reasons}")
            else:
                logger.info(f"Worker [{self.node_id}] auto-resumed ({prev.value} -> online)")
        elif self.auto_pause.low_battery_warning:
            pct = self.auto_pause.last_battery.percent
            logger.warning(f"Worker [{self.node_id}] low battery warning: {pct}% (unplugged)")
        return self.status

    async def _power_monitor_loop(self) -> None:
        while self.is_running and self._ws:
            self.apply_power_policy()
            await asyncio.sleep(self.auto_pause.config.check_interval_seconds)

    async def _heartbeat_loop(self) -> None:
        while self.is_running and self._ws:
            hb = HeartbeatPayload(
                node_id=self.node_id,
                sequence_number=self._seq_num,
                status=self.status,
                active_tasks=self.pool.active_count,
            )
            await self._send(MessageType.HEARTBEAT, hb.model_dump(mode="json"))
            # Send periodic ping to track network RTT
            if self._seq_num % 3 == 0:
                await self._send(MessageType.PING, {})
            await asyncio.sleep(self.config.heartbeat_interval_seconds)

    async def _telemetry_loop(self) -> None:
        while self.is_running and self._ws:
            telem = collect_telemetry(
                node_id=self.node_id,
                active_tasks=self.pool.active_count,
                queued_tasks=0,
                rtt_ms_ewma=self.rtt_ms_ewma,
                upload_mbps_ewma=self.upload_mbps_ewma,
                download_mbps_ewma=self.download_mbps_ewma,
            )
            msg = TelemetryPayload(node_id=self.node_id, telemetry=telem)
            await self._send(MessageType.TELEMETRY, msg.model_dump(mode="json"))
            await asyncio.sleep(self.config.telemetry_interval_seconds)

    async def _listen_loop(self) -> None:
        async for raw_msg in self._ws:
            try:
                # Handle binary frames (chunks)
                if isinstance(raw_msg, bytes):
                    try:
                        task_id, chunk_idx, total_chunks, chunk_data = parse_binary_chunk_frame(raw_msg)
                        assembled = self.chunk_assembler.add_chunk(task_id, chunk_idx, total_chunks, chunk_data)
                        if assembled is not None:
                            self._binary_payloads[task_id] = assembled
                            if task_id in self._payload_events:
                                self._payload_events[task_id].set()
                    except Exception as e:
                        logger.error(f"Error assembling binary chunk: {e}", exc_info=True)
                    continue

                # Handle JSON text frames
                data = json.loads(raw_msg)
                msg = ProtocolMessage.model_validate(data)
                is_valid, sec_err = self.security.validate_incoming(msg)
                if not is_valid:
                    logger.warning(f"Rejected message from orchestrator: {sec_err}")
                    continue
                await self._handle_message(msg)
            except Exception as e:
                logger.error(f"Error handling incoming message: {e}", exc_info=True)

    async def _handle_message(self, msg: ProtocolMessage) -> None:
        if msg.message_type == MessageType.TASK_ASSIGNMENT:
            assignment = TaskAssignmentPayload.model_validate(msg.payload)
            asyncio.create_task(self._process_assignment(assignment))

        elif msg.message_type == MessageType.TASK_CANCEL:
            task_id = msg.payload.get("task_id")
            if task_id:
                logger.info(f"Received cancel request for task {task_id}")
                await self.pool.cancel_task(task_id)

        elif msg.message_type == MessageType.NODE_DRAIN:
            logger.info(f"Node [{self.node_id}] instructed to DRAIN")
            self.status = NodeStatus.DRAINING

        elif msg.message_type == MessageType.NODE_RESUME:
            logger.info(f"Node [{self.node_id}] instructed to RESUME")
            self.status = NodeStatus.ONLINE

        elif msg.message_type == MessageType.PONG:
            orig_str = msg.payload.get("orig_timestamp")
            if orig_str:
                try:
                    orig = datetime.fromisoformat(orig_str)
                    rtt = (utc_now() - orig).total_seconds() * 1000.0
                    if rtt > 0:
                        self.rtt_ms_ewma = (0.75 * self.rtt_ms_ewma + 0.25 * rtt) if self.rtt_ms_ewma > 0 else rtt
                except Exception:
                    pass

    async def _process_assignment(self, assignment: TaskAssignmentPayload) -> None:
        task_id = assignment.task_id
        attempt_id = assignment.attempt_id

        if self.status == NodeStatus.DRAINING:
            rej = TaskRejectedPayload(task_id=task_id, attempt_id=attempt_id, node_id=self.node_id, reason="Node draining")
            await self._send(MessageType.TASK_REJECTED, rej.model_dump(mode="json"))
            return
        if self.status == NodeStatus.MAINTENANCE:
            rej = TaskRejectedPayload(task_id=task_id, attempt_id=attempt_id, node_id=self.node_id, reason="Node in maintenance mode")
            await self._send(MessageType.TASK_REJECTED, rej.model_dump(mode="json"))
            return
        if self._paused_assignments:
            rej = TaskRejectedPayload(task_id=task_id, attempt_id=attempt_id, node_id=self.node_id, reason="Worker assignments paused")
            await self._send(MessageType.TASK_REJECTED, rej.model_dump(mode="json"))
            return

        task_record = {
            "id": task_id,
            "task_id": task_id,
            "attempt_id": attempt_id,
            "task_type": assignment.task_type,
            "priority": assignment.priority,
            "status": "running",
            "started_at": utc_now().isoformat(),
            "payload_summary": {k: str(v) for k, v in assignment.payload.items() if k != "binary_meta"} if isinstance(assignment.payload, dict) else {},
        }
        self._task_history.append(task_record)

        # 1. Send Task Accepted
        acc = TaskAcceptedPayload(task_id=task_id, attempt_id=attempt_id, node_id=self.node_id)
        await self._send(MessageType.TASK_ACCEPTED, acc.model_dump(mode="json"))

        # 2. Send Task Started
        started = TaskStartedPayload(task_id=task_id, attempt_id=attempt_id, node_id=self.node_id)
        await self._send(MessageType.TASK_STARTED, started.model_dump(mode="json"))

        # 3. Handle binary payload if expected
        binary_bytes = None
        if assignment.payload.get("has_binary_payload"):
            meta_dict = assignment.payload.get("binary_meta")
            if meta_dict:
                meta = BinaryPayloadMeta.model_validate(meta_dict)
                self.chunk_assembler.register_expected_payload(meta)

            if task_id not in self._binary_payloads:
                ev = asyncio.Event()
                self._payload_events[task_id] = ev
                try:
                    await asyncio.wait_for(ev.wait(), timeout=min(25.0, assignment.timeout_seconds))
                except asyncio.TimeoutError:
                    task_record["status"] = "failed"
                    task_record["error"] = "Timed out waiting for binary payload chunks"
                    self._tasks_failed_count += 1
                    fail_payload = TaskFailedPayload(
                        task_id=task_id,
                        attempt_id=attempt_id,
                        node_id=self.node_id,
                        error="Timed out waiting for binary payload chunks",
                    )
                    await self._send(MessageType.TASK_FAILED, fail_payload.model_dump(mode="json"))
                    return
                finally:
                    self._payload_events.pop(task_id, None)

            binary_bytes = self._binary_payloads.pop(task_id, None)

        # Progress and checkpoint callbacks
        async def on_progress(pct: float, message: str) -> None:
            task_record["progress"] = pct
            p_payload = TaskProgressPayload(task_id=task_id, attempt_id=attempt_id, node_id=self.node_id, progress=pct, message=message)
            await self._send(MessageType.TASK_PROGRESS, p_payload.model_dump(mode="json"))

        async def on_checkpoint(cp_data: CheckpointData) -> None:
            c_payload = TaskCheckpointPayload(task_id=task_id, attempt_id=attempt_id, node_id=self.node_id, checkpoint=cp_data)
            await self._send(MessageType.TASK_CHECKPOINT, c_payload.model_dump(mode="json"))

        # 4. Execute work
        result: TaskResult = await self.pool.execute_assignment(
            assignment=assignment,
            node_id=self.node_id,
            progress_callback=on_progress,
            checkpoint_callback=on_checkpoint,
            binary_payload=binary_bytes,
        )

        result.worker_hostname = self.capabilities.hostname or "localhost"

        # Store input image artifact locally for Worker Console preview
        if binary_bytes:
            self._artifacts[task_id] = binary_bytes
            self._artifacts[f"art_in_{task_id}"] = binary_bytes
            self._artifacts[f"input_{task_id}"] = binary_bytes

        # Store and upload output annotated image artifact if generated
        if isinstance(result.output, dict) and "_annotated_image_bytes" in result.output:
            ann_bytes = result.output.pop("_annotated_image_bytes", None)
            if ann_bytes:
                art_out_id = result.output.get("annotated_image_artifact_id", f"art_out_{task_id}")
                self._artifacts[art_out_id] = ann_bytes
                self._artifacts[f"annotated_{task_id}"] = ann_bytes
                self._artifacts[f"art_out_{task_id}"] = ann_bytes
                # Upload annotated artifact to Orchestrator
                try:
                    await self._upload_annotated_artifact(task_id, art_out_id, ann_bytes)
                except Exception as e:
                    logger.warning(f"Could not upload output artifact {art_out_id} to orchestrator: {e}")

        task_record["execution_time_seconds"] = result.execution_time_seconds
        task_record["completed_at"] = result.completed_at.isoformat()
        if result.started_at:
            task_record["started_at"] = result.started_at.isoformat()
        task_record["worker_hostname"] = self.capabilities.hostname or "localhost"
        task_record["result"] = result.model_dump(mode="json")
        task_record["output"] = result.output
        task_record["metrics"] = result.metrics

        # 5. Return result
        if result.status == TaskStatus.COMPLETED:
            task_record["status"] = "completed"
            self._tasks_completed_count += 1
            if isinstance(result.output, dict):
                task_record["ai_metadata"] = {
                    "model": result.output.get("model"),
                    "backend": result.output.get("backend"),
                    "inference_latency_ms": result.output.get("inference_latency_ms"),
                    "detections_count": len(result.output.get("detections", [])) if "detections" in result.output else 0,
                }
            done_payload = TaskCompletedPayload(task_id=task_id, attempt_id=attempt_id, node_id=self.node_id, result=result)
            await self._send(MessageType.TASK_COMPLETED, done_payload.model_dump(mode="json"))
        else:
            task_record["status"] = "failed"
            task_record["error"] = result.error or "Unknown execution failure"
            self._tasks_failed_count += 1
            fail_payload = TaskFailedPayload(
                task_id=task_id,
                attempt_id=attempt_id,
                node_id=self.node_id,
                error=result.error or "Unknown execution failure",
                execution_time_seconds=result.execution_time_seconds,
            )
            await self._send(MessageType.TASK_FAILED, fail_payload.model_dump(mode="json"))

    async def _upload_annotated_artifact(self, task_id: str, artifact_id: str, image_bytes: bytes) -> None:
        """Uploads completed annotated image artifact to the currently connected Orchestrator."""
        active_ws_url = self._active_orchestrator_url or self.config.orchestrator_url
        if not active_ws_url or not image_bytes:
            return
        base = to_http_base_url(active_ws_url)
        upload_url = f"{base}/v1/tasks/{task_id}/artifacts/annotated-image"
        headers = {
            "Content-Type": "image/jpeg",
            "X-Node-Token": self.config.join_token or "",
            "X-Artifact-ID": artifact_id,
        }
        loop = asyncio.get_running_loop()
        def _do_post():
            import urllib.request
            req = urllib.request.Request(upload_url, data=image_bytes, headers=headers, method="POST")
            with urllib.request.urlopen(req, timeout=10) as resp:
                return resp.status
        try:
            await loop.run_in_executor(None, _do_post)
            logger.info(f"Node [{self.node_id}] uploaded annotated image artifact {artifact_id} ({len(image_bytes)} bytes)")
        except Exception as e:
            logger.warning(f"Could not upload annotated image artifact {artifact_id} to orchestrator: {e}")

    async def _warmup_model(self, model_name: str) -> None:
        loop = asyncio.get_running_loop()
        try:
            await loop.run_in_executor(None, self.model_provisioner.verify_and_load, model_name)
        except Exception as e:
            logger.warning(f"Background warmup for model {model_name} failed: {e}")



