"""Deterministic driver profiles evaluated against simulation time and distance."""

from dataclasses import dataclass
from math import sin

from .enums import DriveMode, LaunchState

SCENARIOS = {
    "idle": "Stationary, powered auxiliaries",
    "startup": "Off, low voltage, tractive active, ready",
    "normal": "Urban-style repeating acceleration and braking",
    "acceleration": "Full pedal from rest",
    "regenerative-braking": "Accelerate then regenerate to a stop",
    "launch-control": "Standby, armed, active, completed, standby",
    "autocross": "Short track with frequent braking and corners",
    "endurance": "Repeat the track at a sustainable pace",
    "overheating": "Sustained load with degraded heat rejection",
    "bms-fault": "BMS-triggered shutdown",
    "imd-fault": "Insulation-triggered shutdown",
    "missing-messages": "Temporary battery CAN dropout",
    "invalid-sensors": "Stuck and invalid dashboard readings",
    "emergency-shutdown": "Critical shutdown while moving",
}


@dataclass(frozen=True)
class Inputs:
    """Pedal fractions, steering and requested operating state."""

    throttle: float = 0
    brake: float = 0
    steer_deg: float = 0
    powered: bool = True
    tractive: bool = True
    ready: bool = True
    mode: DriveMode = DriveMode.NORMAL
    launch: LaunchState = LaunchState.DISABLED


def driver_inputs(name: str, t: float, speed: float, distance: float, settings: dict) -> Inputs:
    """Return driver commands with no direct mutation of vehicle state."""
    if name == "idle":
        return Inputs(tractive=False, ready=False, mode=DriveMode.OFF)
    if name == "startup":
        low_voltage, high_voltage, ready = settings["startup_times_s"]
        return Inputs(
            powered=t >= low_voltage,
            tractive=t >= high_voltage,
            ready=t >= ready,
            mode=DriveMode.NORMAL if t >= ready else DriveMode.OFF,
        )
    if name == "acceleration":
        return Inputs(min(1, t * 2), mode=DriveMode.RACE)
    if name == "regenerative-braking":
        phase = t % 22
        return Inputs(0.8 if phase < 7 else 0, 0.49 if 7 <= phase < 18 else 0)
    if name == "launch-control":
        if t < 2 or t >= 13:
            return Inputs(launch=LaunchState.STANDBY, mode=DriveMode.LAUNCH)
        if t < 4:
            return Inputs(brake=0.5, launch=LaunchState.ARMED, mode=DriveMode.LAUNCH)
        if t < 9:
            return Inputs(1, launch=LaunchState.ACTIVE, mode=DriveMode.LAUNCH)
        return Inputs(brake=0.25, launch=LaunchState.COMPLETED, mode=DriveMode.LAUNCH)
    if name in ("autocross", "endurance"):
        track = settings["track"]
        progress = distance % sum(segment[0] for segment in track)
        pace = 0.87 if name == "endurance" else 1
        for index, (length, target, steer) in enumerate(track):
            if progress < length:
                next_speed = track[(index + 1) % len(track)][1] * pace / 3.6
                # Preview the next corner with a constant-deceleration braking envelope.
                approach = (next_speed**2 + 2 * 5 * (length - progress)) ** 0.5
                error = min(target * pace / 3.6, approach) - speed
                return Inputs(
                    min(1, max(0, error / 4 + 0.05)),
                    min(0.85, max(0, -error / 2.5)),
                    steer,
                    mode=DriveMode.RACE,
                )
            progress -= length
    if name == "overheating":
        return Inputs(1, mode=DriveMode.RACE)
    phase = t % 30
    if phase < 6:
        return Inputs(0.46 * min(1, phase + 0.2))
    if phase < 18:
        return Inputs(0.14 + 0.06 * sin(phase), steer_deg=2 * sin(phase / 2))
    if phase < 25:
        return Inputs(brake=0.46)
    return Inputs(brake=0.15)
