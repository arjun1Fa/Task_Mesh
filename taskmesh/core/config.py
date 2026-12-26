"""Configuration management for TaskMesh."""

import os
from typing import List, Optional
from pydantic import BaseModel, Field, field_validator, model_validator

from taskmesh.core.enums import SchedulerMode


def _parse_peer_urls(raw: str) -> List[str]:
    return [u.strip().rstrip("/") for u in raw.split(",") if u.strip()]


class OrchestratorConfig(BaseModel):
    host: str = Field(default_factory=lambda: os.getenv("TASKMESH_HOST", "0.0.0.0"))
    port: int = Field(default_factory=lambda: int(os.getenv("TASKMESH_PORT", "8000")))
    join_token: str = Field(default_factory=lambda: os.getenv("TASKMESH_JOIN_TOKEN", "default-mesh-secret"))
    data_dir: str = Field(default_factory=lambda: os.getenv("TASKMESH_DATA_DIR", "./data"))
    db_url: str = Field(default_factory=lambda: os.getenv("TASKMESH_DB_URL", "sqlite:///./taskmesh.db"))

    # Timing & Leases
    heartbeat_interval_seconds: float = Field(default_factory=lambda: float(os.getenv("TASKMESH_HEARTBEAT_INTERVAL", "3.0")))
    node_timeout_seconds: float = Field(default_factory=lambda: float(os.getenv("TASKMESH_NODE_TIMEOUT", "9.0")))
    task_lease_seconds: float = Field(default_factory=lambda: float(os.getenv("TASKMESH_LEASE_SECONDS", "30.0")))
    scheduler_poll_seconds: float = Field(default_factory=lambda: float(os.getenv("TASKMESH_SCHEDULER_POLL", "0.5")))

    # Scheduling Policies
    scheduler_mode: SchedulerMode = Field(
        default_factory=lambda: SchedulerMode(os.getenv("TASKMESH_SCHEDULER_MODE", "adaptive"))
    )
    ewma_alpha: float = Field(default_factory=lambda: float(os.getenv("TASKMESH_EWMA_ALPHA", "0.2")))
    mwu_eta: float = Field(default_factory=lambda: float(os.getenv("TASKMESH_MWU_ETA", "0.1")))
    rl_learning_rate: float = Field(default_factory=lambda: float(os.getenv("TASKMESH_RL_LR", "0.1")))
    rl_discount_factor: float = Field(default_factory=lambda: float(os.getenv("TASKMESH_RL_GAMMA", "0.9")))
    rl_epsilon: float = Field(default_factory=lambda: float(os.getenv("TASKMESH_RL_EPSILON", "0.15")))

    # Standby replication
    standby_mode: bool = Field(default_factory=lambda: os.getenv("TASKMESH_STANDBY_MODE", "false").lower() == "true")
    primary_url: Optional[str] = Field(default_factory=lambda: os.getenv("TASKMESH_PRIMARY_URL", None))
    snapshot_interval_seconds: float = Field(default_factory=lambda: float(os.getenv("TASKMESH_SNAPSHOT_INTERVAL", "5.0")))

    # Symmetric Peer Cluster & Quorum Election
    peer_id: Optional[str] = Field(default_factory=lambda: os.getenv("TASKMESH_PEER_ID", None))
    advertise_url: Optional[str] = Field(default_factory=lambda: os.getenv("TASKMESH_ADVERTISE_URL", None))
    peer_urls: List[str] = Field(default_factory=lambda: _parse_peer_urls(os.getenv("TASKMESH_PEERS", "")))
    election_interval_seconds: float = Field(default_factory=lambda: float(os.getenv("TASKMESH_ELECTION_INTERVAL", "2.0")))

    @field_validator("advertise_url")
    @classmethod
    def _normalize_advertise_url(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        cleaned = value.strip().rstrip("/")
        return cleaned or None

    @field_validator("peer_urls")
    @classmethod
    def _normalize_peer_urls(cls, value: List[str]) -> List[str]:
        return [u.strip().rstrip("/") for u in value if u and u.strip()]

    @model_validator(mode="after")
    def _default_peer_standby(self) -> "OrchestratorConfig":
        if self.peer_urls and "standby_mode" not in self.model_fields_set and os.getenv("TASKMESH_STANDBY_MODE") is None:
            self.standby_mode = True
        return self

    # Security
    secure_mode: bool = Field(default_factory=lambda: os.getenv("TASKMESH_SECURE_MODE", "false").lower() == "true")

    # Wireless & Payload Transfer
    max_payload_size_bytes: int = Field(default_factory=lambda: int(os.getenv("TASKMESH_MAX_PAYLOAD_SIZE", str(50 * 1024 * 1024))))
    chunk_size_bytes: int = Field(default_factory=lambda: int(os.getenv("TASKMESH_CHUNK_SIZE", "65536")))
    enable_discovery: bool = Field(default_factory=lambda: os.getenv("TASKMESH_ENABLE_DISCOVERY", "true").lower() == "true")
    discovery_port: int = Field(default_factory=lambda: int(os.getenv("TASKMESH_DISCOVERY_PORT", "37020")))
    enable_local_execution: bool = Field(default_factory=lambda: os.getenv("TASKMESH_ENABLE_LOCAL_EXEC", "true").lower() == "true")


class NodeConfig(BaseModel):
    node_id: str = Field(default_factory=lambda: os.getenv("TASKMESH_NODE_ID", f"node-{os.getpid()}"))
    orchestrator_url: str = Field(default_factory=lambda: os.getenv("TASKMESH_ORCHESTRATOR_URL", "ws://127.0.0.1:8000/v1/ws/nodes"))
    standby_url: Optional[str] = Field(default_factory=lambda: os.getenv("TASKMESH_STANDBY_URL", None))
    orchestrator_urls: List[str] = Field(default_factory=lambda: _parse_peer_urls(os.getenv("TASKMESH_ORCHESTRATOR_URLS", "")))
    join_token: str = Field(default_factory=lambda: os.getenv("TASKMESH_JOIN_TOKEN", "default-mesh-secret"))

    @field_validator("orchestrator_urls")
    @classmethod
    def _normalize_orchestrator_urls(cls, value: List[str]) -> List[str]:
        return [u.strip().rstrip("/") for u in value if u and u.strip()]
    secure_mode: bool = Field(default_factory=lambda: os.getenv("TASKMESH_SECURE_MODE", "false").lower() == "true")
    worker_concurrency: int = Field(default_factory=lambda: int(os.getenv("TASKMESH_WORKERS", "4")))
    heartbeat_interval_seconds: float = Field(default_factory=lambda: float(os.getenv("TASKMESH_HEARTBEAT_INTERVAL", "3.0")))
    telemetry_interval_seconds: float = Field(default_factory=lambda: float(os.getenv("TASKMESH_TELEMETRY_INTERVAL", "5.0")))
    tags: str = Field(default_factory=lambda: os.getenv("TASKMESH_TAGS", "cpu,general"))
    model_cache_dir: Optional[str] = Field(default_factory=lambda: os.getenv("TASKMESH_MODEL_CACHE_DIR", None))

    # Wireless & Discovery Configuration
    max_payload_size_bytes: int = Field(default_factory=lambda: int(os.getenv("TASKMESH_MAX_PAYLOAD_SIZE", str(50 * 1024 * 1024))))
    chunk_size_bytes: int = Field(default_factory=lambda: int(os.getenv("TASKMESH_CHUNK_SIZE", "65536")))
    enable_discovery: bool = Field(default_factory=lambda: os.getenv("TASKMESH_ENABLE_DISCOVERY", "true").lower() == "true")
    discovery_port: int = Field(default_factory=lambda: int(os.getenv("TASKMESH_DISCOVERY_PORT", "37020")))
    is_local: bool = Field(default_factory=lambda: os.getenv("TASKMESH_IS_LOCAL", "false").lower() == "true")
    lan_ip: Optional[str] = Field(default_factory=lambda: os.getenv("TASKMESH_LAN_IP", None))
    lan_port: Optional[int] = Field(default_factory=lambda: int(os.getenv("TASKMESH_LAN_PORT", "0")) or None)
    console_host: str = Field(default_factory=lambda: os.getenv("TASKMESH_CONSOLE_HOST", "127.0.0.1"))
    console_port: Optional[int] = Field(default_factory=lambda: int(os.getenv("TASKMESH_CONSOLE_PORT", "0")) or None)

