"""Load and validate YAML configuration and command-line overrides."""

from dataclasses import dataclass
from math import isfinite
from pathlib import Path
from typing import Any

import yaml

from .constants import ROOT

BACKENDS = ("console", "virtual", "socketcan", "udp", "pcan", "kvaser", "slcan", "vector")
LEVELS = ("DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL")


@dataclass
class Configuration:
    """Validated simulator and vehicle settings."""

    run: dict[str, Any]
    car: dict[str, Any]


def read_yaml(path: Path) -> dict[str, Any]:
    """Read a YAML mapping with path-aware errors."""
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, yaml.YAMLError) as exc:
        raise ValueError(f"Cannot read configuration {path}: {exc}") from exc
    if not isinstance(data, dict):
        raise ValueError(f"{path}: expected a YAML mapping")
    return data


def number(
    value: Any, name: str, minimum: float, maximum: float = float("inf"), *, integer: bool = False
) -> None:
    """Validate a finite number in the inclusive range."""
    if (
        type(value) not in (int, float)
        or (isinstance(value, float) and not isfinite(value))
        or not minimum <= value <= maximum
        or (integer and type(value) is not int)
    ):
        kind = "integer" if integer else "number"
        raise ValueError(f"{name} must be a {kind} between {minimum} and {maximum}")


def _merge(base: dict, overrides: dict, prefix: str = "") -> None:
    for key, value in overrides.items():
        name = f"{prefix}{key}"
        if key not in base:
            raise ValueError(f"Unknown configuration key {name}")
        if isinstance(base[key], dict) and key not in ("message_rates", "groups"):
            if not isinstance(value, dict):
                raise ValueError(f"{name} must be a mapping")
            _merge(base[key], value, f"{name}.")
        else:
            base[key] = value


def load_configuration(
    config: Path | None = None, vehicle: Path | None = None, overrides: dict | None = None
) -> Configuration:
    """Merge custom files over bundled defaults, then apply CLI overrides."""
    run = read_yaml(ROOT / "config/simulator.yaml")
    car = read_yaml(ROOT / "config/vehicle.yaml")
    for path, base in ((config, run), (vehicle, car)):
        if path is not None:
            _merge(base, read_yaml(path))
    for key, value in (overrides or {}).items():
        if key in run:
            run[key] = value
        elif key == "initial_soc":
            car["battery"]["initial_soc_percent"] = value
        elif key == "ambient_temp":
            car["environment"]["ambient_temperature_c"] = value
        elif key == "seed":
            car["simulation"]["random_seed"] = value
        elif key == "no_noise":
            car["simulation"]["sensor_noise_enabled"] = False

    if run["backend"] not in BACKENDS:
        raise ValueError(f"Unknown backend {run['backend']!r}")
    if run["log_level"] not in LEVELS:
        raise ValueError(f"log_level must be one of {', '.join(LEVELS)}")
    if not isinstance(run["host"], str) or not run["host"].strip():
        raise ValueError("host must be a nonempty hostname or IP address")
    if run["channel"] is not None and (
        not isinstance(run["channel"], str) or not run["channel"].strip()
    ):
        raise ValueError("channel must be a nonempty string")
    for key, lo, hi, integer in (
        ("bitrate", 1000, 1000000, True),
        ("port", 1, 65535, True),
        ("time_scale", 0.001, 1000, False),
        ("duration", 0, 1e9, False),
    ):
        if key != "duration" or run[key] is not None:
            number(run[key], key, lo, hi, integer=integer)
    for key in ("latch_safety_faults", "diagnostics_during_shutdown"):
        if type(run[key]) is not bool:
            raise ValueError(f"{key} must be true or false")

    times = run["startup_times_s"]
    if not isinstance(times, list) or len(times) != 3:
        raise ValueError("startup_times_s needs three increasing timestamps")
    for val in times:
        number(val, "startup_times_s", 0, 1e9)
    if not times[0] < times[1] < times[2]:
        raise ValueError("startup_times_s needs three increasing timestamps")
    if not isinstance(run["track"], list) or not run["track"]:
        raise ValueError("track must contain at least one segment")
    for segment in run["track"]:
        if not isinstance(segment, list) or len(segment) != 3:
            raise ValueError("track segment must contain length, target speed and steering")
        for val, name, lo, hi in zip(
            segment, ("length", "speed", "steering"), (0.1, 1, -45), (1e6, 250, 45)
        ):
            number(val, f"track {name}", lo, hi)
    rates = run["message_rates"]
    if not isinstance(rates, dict) or not rates:
        raise ValueError("message_rates must be a nonempty mapping")
    for key, val in rates.items():
        if not isinstance(key, str):
            raise ValueError("message_rates keys must be DBC names")
        number(val, f"message_rates.{key}", 0, 1000)
    groups = run["groups"]
    if not isinstance(groups, dict):
        raise ValueError("groups must be a mapping")
    for key, values in groups.items():
        if (
            not isinstance(key, str)
            or key == "all"
            or not isinstance(values, list)
            or not values
            or any(not isinstance(v, str) or v not in rates for v in values)
        ):
            raise ValueError(f"groups.{key} must list configured message names (all is reserved)")

    for section, fields in car.items():
        for key, val in fields.items():
            name = f"{section}.{key}"
            if key == "sensor_noise_enabled":
                if type(val) is not bool:
                    raise ValueError(f"{name} must be true or false")
            elif isinstance(val, dict):
                for field, item in val.items():
                    number(
                        item,
                        f"{name}.{field}",
                        0.01 if field in ("capacity_j_per_c", "transfer_w_per_c") else -80,
                        1e9,
                    )
                if not val["warning_c"] < val["derate_c"] < val["critical_c"]:
                    raise ValueError(f"{name} needs warning < derate < critical")
            elif key == "random_seed":
                number(val, name, -(2**63), 2**63 - 1, integer=True)
            elif key == "ambient_temperature_c":
                number(val, name, -60, 80)
            elif key == "timestep_ms":
                number(val, name, 1, 100, integer=True)
            elif key == "series_cells":
                number(val, name, 1, 1000, integer=True)
            elif key in (
                "efficiency",
                "inverter_efficiency",
                "regen_blend",
                "passive_fraction",
                "wheel_slip_fraction",
            ):
                number(val, name, 0.01 if "efficiency" in key else 0, 1)
            elif key.endswith("_percent"):
                number(val, name, 0, 100)
            else:
                optional_zero = (
                    "spread",
                    "noise",
                    "resistance",
                    "drag_area",
                    "auxiliary",
                    "maximum_charge",
                    "maximum_discharge",
                    "regen_torque",
                    "copper_loss",
                    "fan_w",
                    "radiator",
                )
                number(val, name, 0 if any(part in key for part in optional_zero) else 0.001, 1e9)
    battery = car["battery"]
    if battery["low_soc_cutoff_percent"] >= battery["low_soc_derating_percent"]:
        raise ValueError("battery low_soc_cutoff_percent must be below low_soc_derating_percent")
    return Configuration(run, car)
