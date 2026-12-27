"""Smart Auto-Pause policy and battery monitoring for TaskMesh worker nodes."""

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Set

import psutil

from taskmesh.core.enums import NodeStatus


@dataclass
class BatteryReading:
    """Snapshot of the device battery / power state."""

    has_battery: bool
    percent: Optional[float] = None
    power_plugged: Optional[bool] = None


@dataclass
class PowerPolicyConfig:
    """Configurable thresholds for Smart Auto-Pause.

    Defaults:
    - Unplugged laptops remain ONLINE above the pause threshold.
    - Warning zone: 30% down to (low_battery_threshold + 1)% -> ONLINE + warning.
    - Auto-pause zone: <= 20% -> DRAINING (protects battery before it gets low).
    - Resume hysteresis: plugged in OR charged back up to >= 25%.
    - Optional charger-only mode: set pause_on_unplugged=True.
    """

    warning_battery_threshold: int = 30
    low_battery_threshold: int = 20
    resume_battery_threshold: int = 25
    pause_on_unplugged: bool = False
    check_interval_seconds: float = 5.0


def read_battery() -> BatteryReading:
    """Reads battery status via psutil. Desktops with no battery return has_battery=False."""
    try:
        bat = psutil.sensors_battery()
    except Exception:
        return BatteryReading(has_battery=False)
    if bat is None:
        return BatteryReading(has_battery=False)
    return BatteryReading(
        has_battery=True,
        percent=round(float(bat.percent), 1),
        power_plugged=bool(bat.power_plugged),
    )


@dataclass
class SmartAutoPauseController:
    """Tracks independent pause reasons so manual Focus Mode and battery rules never conflict."""

    config: PowerPolicyConfig = field(default_factory=PowerPolicyConfig)
    focus_mode: bool = False
    manual_drain: bool = False
    low_battery_warning: bool = False
    pause_reasons: Set[str] = field(default_factory=set)
    last_battery: BatteryReading = field(default_factory=lambda: BatteryReading(has_battery=False))

    def evaluate(self, battery: Optional[BatteryReading] = None) -> NodeStatus:
        """Evaluates power state + manual flags and returns the desired NodeStatus."""
        reading = battery if battery is not None else read_battery()
        self.last_battery = reading

        if not reading.has_battery or reading.power_plugged is True:
            self.pause_reasons.discard("unplugged")
            self.pause_reasons.discard("low_battery")
            self.low_battery_warning = False
        else:
            # Unplugged with a battery
            if self.config.pause_on_unplugged:
                self.pause_reasons.add("unplugged")
            else:
                self.pause_reasons.discard("unplugged")

            pct = reading.percent
            if pct is not None:
                if pct <= self.config.low_battery_threshold:
                    self.pause_reasons.add("low_battery")
                    self.low_battery_warning = True
                elif "low_battery" in self.pause_reasons:
                    # Hysteresis: stay paused until charged to resume threshold
                    if pct >= self.config.resume_battery_threshold:
                        self.pause_reasons.discard("low_battery")
                        self.low_battery_warning = pct <= self.config.warning_battery_threshold
                    else:
                        self.low_battery_warning = True
                else:
                    self.low_battery_warning = pct <= self.config.warning_battery_threshold
            else:
                self.low_battery_warning = False

        if self.focus_mode:
            self.pause_reasons.add("focus_mode")
        else:
            self.pause_reasons.discard("focus_mode")

        if self.manual_drain:
            self.pause_reasons.add("manual_drain")
        else:
            self.pause_reasons.discard("manual_drain")

        return self.desired_status()

    def set_focus_mode(self, enabled: bool) -> NodeStatus:
        self.focus_mode = bool(enabled)
        return self.evaluate(self.last_battery)

    def set_manual_drain(self, enabled: bool) -> NodeStatus:
        self.manual_drain = bool(enabled)
        return self.evaluate(self.last_battery)

    def update_policy(
        self,
        warning_battery_threshold: Optional[int] = None,
        low_battery_threshold: Optional[int] = None,
        resume_battery_threshold: Optional[int] = None,
        pause_on_unplugged: Optional[bool] = None,
    ) -> NodeStatus:
        new_warning = self.config.warning_battery_threshold if warning_battery_threshold is None else int(warning_battery_threshold)
        new_low = self.config.low_battery_threshold if low_battery_threshold is None else int(low_battery_threshold)
        new_resume = self.config.resume_battery_threshold if resume_battery_threshold is None else int(resume_battery_threshold)
        new_unplugged = self.config.pause_on_unplugged if pause_on_unplugged is None else bool(pause_on_unplugged)

        if not (0 <= new_low <= 100 and 0 <= new_warning <= 100 and 0 <= new_resume <= 100):
            raise ValueError("Battery thresholds must be between 0 and 100.")
        if new_low >= new_resume:
            raise ValueError("low_battery_threshold must be less than resume_battery_threshold.")

        self.config.warning_battery_threshold = new_warning
        self.config.low_battery_threshold = new_low
        self.config.resume_battery_threshold = new_resume
        self.config.pause_on_unplugged = new_unplugged
        return self.evaluate(self.last_battery)

    def desired_status(self) -> NodeStatus:
        return NodeStatus.DRAINING if self.pause_reasons else NodeStatus.ONLINE

    def to_dict(self) -> Dict[str, Any]:
        reasons: List[str] = sorted(self.pause_reasons)
        return {
            "paused": bool(self.pause_reasons),
            "pause_reasons": reasons,
            "focus_mode": self.focus_mode,
            "manual_drain": self.manual_drain,
            "low_battery_warning": self.low_battery_warning,
            "battery": {
                "has_battery": self.last_battery.has_battery,
                "percent": self.last_battery.percent,
                "power_plugged": self.last_battery.power_plugged,
            },
            "policy": {
                "warning_battery_threshold": self.config.warning_battery_threshold,
                "low_battery_threshold": self.config.low_battery_threshold,
                "resume_battery_threshold": self.config.resume_battery_threshold,
                "pause_on_unplugged": self.config.pause_on_unplugged,
                "check_interval_seconds": self.config.check_interval_seconds,
            },
        }
