"""Time-scheduled state faults and post-model telemetry corruption."""

import logging
import re
from dataclasses import dataclass, field
from random import Random

FAULT_TYPES = {
    "bms",
    "imd",
    "emergency-shutdown",
    "accelerator",
    "brake",
    "motor",
    "inverter",
    "cooling-pump",
    "battery-overheat",
    "motor-overheat",
    "inverter-overheat",
    "low-soc",
    "missing",
    "packet-loss",
    "stuck",
    "invalid",
    "spike",
}
CRITICAL = {"bms", "imd", "emergency-shutdown", "accelerator", "brake", "motor", "inverter"}
SIGNAL_FAULTS = {"stuck", "invalid", "spike"}
MESSAGE_FAULTS = {"missing", "packet-loss"}
LOGGER = logging.getLogger(__name__)


@dataclass(frozen=True)
class Fault:
    """Schedule a fault starting at a simulation timestamp."""

    kind: str
    start: float
    duration: float | None = None
    target: str | None = None
    severity: float | None = None


def parse_fault(spec: str, *, dropout: bool = False) -> Fault:
    """Parse TYPE[=TARGET]@START[:DURATION][%SEVERITY]."""
    pattern = r"([^@%:]+)@(\d+(?:\.\d+)?)(?::(\d+(?:\.\d+)?))?(?:%(\d+(?:\.\d+)?))?"
    match = re.fullmatch(pattern, spec)
    if not match:
        raise ValueError(f"Invalid fault {spec!r}. Use TYPE[=TARGET]@START[:DURATION][%SEVERITY]")
    head, start, duration, severity = match.groups()
    kind, sep, target = ("missing", "=", head) if dropout else head.partition("=")
    if kind not in FAULT_TYPES:
        raise ValueError(f"Unknown fault type {kind!r}")
    if (kind in SIGNAL_FAULTS | MESSAGE_FAULTS and not target) or (
        kind not in SIGNAL_FAULTS | MESSAGE_FAULTS and sep
    ):
        raise ValueError(f"Invalid target for {kind}; message and signal faults require targets")
    start, duration, severity = (
        float(start),
        float(duration) if duration else None,
        (float(severity) if severity else None),
    )
    if start > 1e9 or (duration is not None and not 0 < duration <= 1e9):
        raise ValueError("Fault times must be finite and duration must be positive")
    if severity is not None:
        limit = (
            1
            if kind == "packet-loss"
            else (
                100
                if kind == "low-soc"
                else 1e6 if kind.endswith("-overheat") or kind == "spike" else None
            )
        )
        if limit is None or not 0 <= severity <= limit:
            raise ValueError(f"Unsupported severity for {kind}: {severity}")
    return Fault(kind, start, duration, target or None, severity)


def scenario_faults(name: str) -> list[Fault]:
    """Return demonstration fault schedules independent of driver scripts."""
    defaults = {
        "bms-fault": [Fault("bms", 5)],
        "imd-fault": [Fault("imd", 5)],
        "emergency-shutdown": [Fault("emergency-shutdown", 5)],
        "overheating": [Fault("motor-overheat", 0, severity=145000)],
        "missing-messages": [Fault("missing", 5, 5, "battery")],
        "invalid-sensors": [
            Fault("stuck", 3, 3, "VehicleDynamics.VehicleSpeed"),
            Fault("spike", 7, 0.5, "VehicleDynamics.VehicleSpeed", 100),
            Fault("invalid", 9, 4, "BatteryTelemetry.StateOfCharge"),
        ],
    }
    return defaults.get(name, [])


@dataclass
class FaultManager:
    """Track active events, latching and seeded dropout decisions."""

    faults: list[Fault]
    latch: bool
    rng: Random
    targets: dict[Fault, set[str]] = field(default_factory=dict)
    active: set[Fault] = field(default_factory=set, init=False)
    frozen: dict[Fault, float] = field(default_factory=dict, init=False)
    thermal_latched: bool = False

    def update(self, timestamp: float) -> None:
        """Apply activation and clearance at simulation-time boundaries."""
        active = {
            f
            for f in self.faults
            if timestamp >= f.start
            and (
                f.duration is None
                or (self.latch and f.kind in CRITICAL)
                or timestamp < f.start + f.duration
            )
        }
        for fault in self.faults:
            if fault in active and fault not in self.active:
                LOGGER.warning(
                    "Fault %s %s activated at %.3fs", fault.kind, fault.target or "", timestamp
                )
            if fault in self.active and fault not in active:
                LOGGER.info("Fault %s cleared at %.3fs", fault.kind, timestamp)
                self.frozen.pop(fault, None)
        self.active = active

    def has(self, kind: str) -> bool:
        """Whether a fault of this type is active."""
        return any(f.kind == kind for f in self.active)

    def severity(self, kind: str, default: float) -> float | None:
        """Return the latest active override in schedule order."""
        for fault in reversed(self.faults):
            if fault.kind == kind and fault in self.active:
                return default if fault.severity is None else fault.severity
        return None

    def drops(self, message: str) -> bool:
        """Decide whether an otherwise due message should be suppressed."""
        for fault in self.faults:
            if fault in self.active and message in self.targets.get(fault, ()):
                if fault.kind == "missing":
                    return True
                if fault.kind == "packet-loss" and self.rng.random() < (
                    0.25 if fault.severity is None else fault.severity
                ):
                    return True
        return False

    def corrupt(self, signal: str, value: float, invalid: float) -> float:
        """Override only the transmitted measurement, leaving physics intact."""
        for fault in self.faults:
            if fault not in self.active or fault.target != signal:
                continue
            if fault.kind == "stuck":
                value = self.frozen.setdefault(fault, value)
            elif fault.kind == "invalid":
                value = invalid
            elif fault.kind == "spike":
                value += 100 if fault.severity is None else fault.severity
        return value
