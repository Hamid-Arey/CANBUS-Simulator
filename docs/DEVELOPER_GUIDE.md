# Developer guide

## Modules

| Module | Responsibility |
| --- | --- |
| `main.py`, `cli.py` | Entry point, argparse, logging and lifecycle |
| `configuration.py`, `constants.py`, `enums.py` | YAML validation, shared constants and protocol state values |
| `engine.py`, `scheduler.py` | Simulation events, message rates, deterministic stepping and CSV |
| `vehicle.py`, `motor.py` | Central state, force integration, brake blend and torque/power conversion |
| `battery.py`, `thermal.py` | Charge, voltage, current, losses and heat exchange |
| `scenarios.py`, `faults.py` | Driver profiles, scheduled state effects and transport or sensor faults |
| `telemetry.py` | Unit conversions, sensor noise, DBC validation and encoding |
| `can_bus.py` | Console, UDP and python-can transport lifecycles |

## Change telemetry or replace the protocol

1. Add or update the signal or frame in a DBC. Give each message a unique standard CAN ID and up to eight bytes. Choose a scale, offset, sign and range that cover the intended physical measurement. Preserve existing IDs, bit positions and choice codes when dashboard compatibility matters.
2. Map the physical measurement to its message and signal name in `Telemetry.snapshot`. Convert SI units once there. Keep packing and scaling in the DBC. Update choice enums and invalid-sensor conventions where applicable.
3. Update the name-based `message_rates` and `groups` mappings. Update `DIAGNOSTICS`, demonstration fault targets and dashboard examples if their referenced names change. Set disabled message rates to zero or omit them from a replacement rates map.
4. Point `--dbc` and `--config` to the official files and verify with `--list-messages`. If only IDs or compatible scaling change, a new DBC can be used with the existing signal mapping. Renames, added signals and unsupported layouts such as CAN FD or multiplexing require implementation changes.
5. For a checked-in protocol revision, regenerate the reference with `python -m scripts.generate_protocol`, update golden payload and enum tests, and verify the same DBC in the dashboard and simulator. Treat incompatible wire changes as a new protocol revision.

## Extend the simulation

Add a scenario name and description to `SCENARIOS` and implement a driver branch using `Inputs`. Keep vehicle physics in `Vehicle.step`. For a demonstration fault schedule, register it in `scenario_faults`. Parameterized tests exercise every registered scenario.

Add a fault name and its target or severity validation to `faults.py`, document timing and latching, then apply it in the model for physical effects or the telemetry path for sensor and communication effects. Test at activation, just before clearance and at clearance.

Add a transport by implementing the `Transport.send` protocol and opening it in `open_transport` with explicit cleanup. Register the backend in configuration and verify physical authorization before opening hardware.

## Test

Install `requirements-dev.txt`, run `python -m ruff format .`, `python -m ruff check .` and `python -m pytest`. Use `Engine.step()` for deterministic physics tests and `Engine.frames_until(duration)` for scheduled test frames. UDP integration exercises two processes over loopback. The virtual backend test exercises same-process python-can delivery. See [architecture](ARCHITECTURE.md) for lifecycle details.
