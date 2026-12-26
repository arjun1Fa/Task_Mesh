"""Unified single-device peer launcher for TaskMesh.

Runs BOTH the local Orchestrator Peer and the local Worker Agent as managed
child processes with prefixed logs, startup synchronization, and graceful
SIGINT/SIGTERM shutdown.
"""

import argparse
import os
import signal
import socket
import subprocess
import sys
import threading
import time
import urllib.request
from typing import List, Optional


def _stream_output(proc: subprocess.Popen, prefix: str) -> None:
    """Streams child stdout/stderr lines with a consistent label prefix."""
    if proc.stdout is None:
        return
    try:
        for line in proc.stdout:
            sys.stdout.write(f"{prefix} {line}")
            sys.stdout.flush()
    except Exception:
        pass


def _wait_for_local_health(port: int, timeout_seconds: float = 20.0) -> bool:
    """Waits until the local orchestrator binds and serves GET /health."""
    url = f"http://127.0.0.1:{port}/health"
    deadline = time.monotonic() + timeout_seconds
    while time.monotonic() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=1.0) as resp:
                if resp.status == 200:
                    return True
        except Exception:
            time.sleep(0.25)
    return False


def build_orchestrator_command(args: argparse.Namespace, python_bin: Optional[str] = None) -> List[str]:
    """Constructs the subprocess command for the local Orchestrator peer."""
    cmd = [
        python_bin or sys.executable,
        "-m",
        "taskmesh.orchestrator.main",
        "--host",
        args.host,
        "--port",
        str(args.port),
        "--peers",
        args.peers,
    ]
    if args.peer_id:
        cmd.extend(["--peer-id", args.peer_id])
    if args.advertise_url:
        cmd.extend(["--advertise-url", args.advertise_url])
    if args.mode:
        cmd.extend(["--mode", args.mode])
    if args.token:
        cmd.extend(["--token", args.token])
    if args.db:
        cmd.extend(["--db", args.db])
    if args.secure:
        cmd.append("--secure")
    if args.heartbeat_interval is not None:
        cmd.extend(["--heartbeat-interval", str(args.heartbeat_interval)])
    if args.node_timeout is not None:
        cmd.extend(["--node-timeout", str(args.node_timeout)])
    if args.lease_seconds is not None:
        cmd.extend(["--lease-seconds", str(args.lease_seconds)])
    return cmd


def build_worker_command(args: argparse.Namespace, python_bin: Optional[str] = None) -> List[str]:
    """Constructs the subprocess command for the local Worker Agent."""
    node_id = args.node_id or args.peer_id or socket.gethostname()
    cmd = [
        python_bin or sys.executable,
        "-m",
        "taskmesh.node.main",
        "--node-id",
        node_id,
        "--orchestrator-urls",
        args.peers,
        "--workers",
        str(args.workers),
    ]
    if args.tags:
        cmd.extend(["--tags", args.tags])
    if args.token:
        cmd.extend(["--token", args.token])
    if args.secure:
        cmd.append("--secure")
    if args.local:
        cmd.append("--local")
    if args.console_port is not None:
        cmd.extend(["--console-port", str(args.console_port)])
    if args.console_host:
        cmd.extend(["--console-host", args.console_host])
    if args.model_cache_dir:
        cmd.extend(["--model-cache-dir", args.model_cache_dir])
    if args.no_discovery:
        cmd.append("--no-discovery")
    if args.heartbeat_interval is not None:
        cmd.extend(["--heartbeat-interval", str(args.heartbeat_interval)])
    return cmd


def _terminate_process(proc: Optional[subprocess.Popen], label: str) -> None:
    if proc is None or proc.poll() is not None:
        return
    try:
        proc.terminate()
        proc.wait(timeout=3.0)
    except Exception:
        try:
            proc.kill()
            proc.wait(timeout=2.0)
        except Exception:
            pass
    print(f"[PEER] Stopped {label}", flush=True)


def parse_args(argv: Optional[List[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="taskmesh-peer",
        description="Launch a symmetric TaskMesh peer (local Orchestrator + local Worker Agent)",
    )
    # Peer & Orchestrator options
    parser.add_argument("--peers", type=str, required=True, help="Comma-separated ordered list of all orchestrator peer URLs")
    parser.add_argument("--advertise-url", type=str, default=None, help="Advertised HTTP URL for this orchestrator peer")
    parser.add_argument("--peer-id", type=str, default=None, help="Unique peer ID (defaults to hostname)")
    parser.add_argument("--host", type=str, default="0.0.0.0", help="Orchestrator bind host (default: 0.0.0.0)")
    parser.add_argument("--port", type=int, default=8000, help="Orchestrator bind port (default: 8000)")
    parser.add_argument("--mode", type=str, default=None, choices=["adaptive", "round_robin", "least_loaded", "highest_bid"], help="Scheduler mode")
    parser.add_argument("--token", type=str, default=None, help="Cluster join token")
    parser.add_argument("--db", type=str, default=None, help="SQLite database path")
    parser.add_argument("--secure", action="store_true", help="Enable HMAC message signing and replay protection")
    parser.add_argument("--heartbeat-interval", type=float, default=None, help="Heartbeat interval in seconds")
    parser.add_argument("--node-timeout", type=float, default=None, help="Node timeout threshold in seconds")
    parser.add_argument("--lease-seconds", type=float, default=None, help="Task lease duration in seconds")

    # Worker options
    parser.add_argument("--node-id", type=str, default=None, help="Worker node ID (defaults to --peer-id or hostname)")
    parser.add_argument("--workers", type=int, default=4, help="Worker concurrency slots (default: 4)")
    parser.add_argument("--console-port", type=int, default=None, help="Local worker console HTTP port (e.g. 8081)")
    parser.add_argument("--console-host", type=str, default="127.0.0.1", help="Local worker console bind host (default: 127.0.0.1)")
    parser.add_argument("--tags", type=str, default=None, help="Comma-separated worker capability tags")
    parser.add_argument("--local", action="store_true", help="Mark local worker as co-located compute")
    parser.add_argument("--model-cache-dir", type=str, default=None, help="Custom directory for YOLO model weights")
    parser.add_argument("--no-discovery", action="store_true", help="Disable UDP broadcast discovery on worker")
    return parser.parse_args(argv)


def main(argv: Optional[List[str]] = None) -> None:
    args = parse_args(argv)
    if not args.peer_id:
        args.peer_id = socket.gethostname()
    if not args.node_id:
        args.node_id = args.peer_id

    env = os.environ.copy()
    env["PYTHONUNBUFFERED"] = "1"

    orch_cmd = build_orchestrator_command(args)
    worker_cmd = build_worker_command(args)

    stop_event = threading.Event()
    p_orch: Optional[subprocess.Popen] = None
    p_worker: Optional[subprocess.Popen] = None

    def _handle_signal(signum: int, _frame: object) -> None:
        print(f"\n[PEER] Received signal {signum}, shutting down gracefully...", flush=True)
        stop_event.set()

    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            signal.signal(sig, _handle_signal)
        except Exception:
            pass

    print("=" * 64, flush=True)
    print(f"[PEER] Launching TaskMesh Symmetric Peer '{args.peer_id}'", flush=True)
    print(f"[PEER] Orchestrator bind: http://{args.host}:{args.port} (advertise={args.advertise_url})", flush=True)
    print(f"[PEER] Cluster peers:     {args.peers}", flush=True)
    print(f"[PEER] Worker node ID:    {args.node_id} (workers={args.workers})", flush=True)
    print("=" * 64, flush=True)

    exit_code = 0
    try:
        p_orch = subprocess.Popen(
            orch_cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1,
            env=env,
        )
        t_orch = threading.Thread(target=_stream_output, args=(p_orch, "[ORCH]"), daemon=True)
        t_orch.start()

        print(f"[PEER] Waiting for local orchestrator health on http://127.0.0.1:{args.port}/health ...", flush=True)
        if not _wait_for_local_health(args.port, timeout_seconds=20.0):
            print("[PEER] Local orchestrator failed to become healthy within timeout.", flush=True)
            exit_code = 1
            return

        if stop_event.is_set():
            return

        p_worker = subprocess.Popen(
            worker_cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1,
            env=env,
        )
        t_worker = threading.Thread(target=_stream_output, args=(p_worker, "[WORKER]"), daemon=True)
        t_worker.start()

        print("[PEER] Both orchestrator and worker are running. Press Ctrl+C to stop.", flush=True)

        while not stop_event.is_set():
            if p_orch.poll() is not None:
                print(f"[PEER] Orchestrator exited unexpectedly with code {p_orch.returncode}.", flush=True)
                exit_code = p_orch.returncode or 1
                break
            if p_worker.poll() is not None:
                print(f"[PEER] Worker exited unexpectedly with code {p_worker.returncode}.", flush=True)
                exit_code = p_worker.returncode or 1
                break
            time.sleep(0.5)

    except KeyboardInterrupt:
        print("\n[PEER] KeyboardInterrupt received, shutting down...", flush=True)
    finally:
        _terminate_process(p_worker, "WORKER")
        _terminate_process(p_orch, "ORCH")

    if exit_code != 0:
        sys.exit(exit_code)


if __name__ == "__main__":
    main()
