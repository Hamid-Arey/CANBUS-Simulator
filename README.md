# Ravens Racing Electric Formula SAE CAN Simulator

A standalone Python CLI for developing and testing the electric Formula SAE dashboard without the race car. It generates interconnected EV telemetry from a fixed-step physical model and encodes it as Classical CAN using a DBC.

**Use isolated development networks.** The bundled protocol and vehicle parameters are temporary development definitions. The simulator sends telemetry only. An active vehicle may interpret overlapping identifiers as real traffic, so keep the simulator off the race car network. Physical CAN requires explicit authorization and is intended for an isolated bench.

## Quick start

Install Python 3.11 or newer. From the repository root:

```sh
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python main.py --scenario normal --duration 5 --decoded
```

On Windows PowerShell, use `py -3 -m venv .venv` and `.\.venv\Scripts\Activate.ps1`. On systems where the executable is `python3`, use it to create the environment. After activation, use `python`. Omit `--duration` for a continuous run and press Ctrl+C to stop.

```text
     0.000s  100 [7] 00 00 00 00 00 00 01  VehicleDynamics {'VehicleSpeed': 0.0, 'LongitudinalAcceleration': 0.0, 'LateralAcceleration': 0.0, 'Stationary': 'True'}
```

## Features

- EV speed, torque, power, temperatures, battery charge and energy, wheel speeds, launch control, lap times and simulated safety states.
- Scheduled faults and message dropout, adjustable CAN rates and simulation pace, seeded sensor noise and decoded CSV recording.
- Windows, macOS and Linux, including Raspberry Pi Linux, through console, UDP or Python virtual CAN. SocketCAN is available on Linux.

| Backend | Use |
| --- | --- |
| `console` | Default, hardware-free hex frames with optional decoded values |
| `udp` | Separate applications or computers, default destination `127.0.0.1:5005` |
| `virtual` | python-can endpoints inside one Python process |
| `socketcan` | Linux `vcan0` or an explicitly authorized physical interface |
| `pcan`, `kvaser`, `slcan`, `vector` | Optional python-can driver paths for authorized isolated benches |

Scenarios include `idle`, `startup`, `normal`, `acceleration`, `regenerative-braking`, `launch-control`, `autocross`, `endurance`, `overheating`, `bms-fault`, `imd-fault`, `missing-messages`, `invalid-sensors` and `emergency-shutdown`. Use `--list-scenarios`, `--list-messages` and `--list-faults` to inspect options.

```mermaid
flowchart LR
  A[CLI and YAML] --> B[Scenario and fault schedules]
  B --> C[Fixed-step EV model]
  C --> D[Scheduled snapshots]
  D --> E[DBC encoder]
  E --> F[CAN, UDP or console]
  E --> G[Optional CSV]
```

## Repository

- `main.py` and `simulator/` hold the CLI and simulator.
- `config/` holds simulator settings, illustrative vehicle parameters and the temporary DBC.
- `examples/` contains CAN and UDP receivers and a single-frame decoder.
- `scripts/` manages Linux vcan and regenerates the protocol reference.
- `docs/`, `tests/` and `.github/workflows/` contain guides, hardware-free tests and CI.

## Documentation and tests

- [User guide](docs/USER_GUIDE.md) and [troubleshooting](docs/TROUBLESHOOTING.md)
- [Scenarios](docs/SCENARIOS.md) and [fault injection](docs/FAULT_INJECTION.md)
- [CAN protocol](docs/CAN_PROTOCOL.md) and [dashboard integration](docs/DASHBOARD_INTEGRATION.md)
- [Architecture](docs/ARCHITECTURE.md), [vehicle model](docs/VEHICLE_MODEL.md) and [developer guide](docs/DEVELOPER_GUIDE.md)
- [Contributing](CONTRIBUTING.md)

```sh
python -m pip install -r requirements-dev.txt
python -m ruff check .
python -m ruff format --check .
python -m pytest
```

The vehicle is a simplified longitudinal dashboard model with illustrative thermal, battery and safety behavior. UDP packets can be lost or reordered. Software timing depends on host scheduling, and optional physical adapters require separate driver and hardware verification. Vehicle and safety validation requires physical testing. Licensing is pending a team decision.
