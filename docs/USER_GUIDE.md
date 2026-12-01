# User guide

## Install and run

Install Python 3.11 or newer using your OS package manager or the Python installer. Check its version with `python3 --version` on macOS or Linux or `py -3 --version` on Windows. Open a terminal in the checkout directory containing `main.py`.

macOS, Linux and Raspberry Pi:

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python main.py --scenario normal --duration 5
```

Windows PowerShell:

```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python main.py --scenario normal --duration 5
```

If PowerShell blocks activation, run `.\.venv\Scripts\python.exe` in place of `python`. Linux distributions may package virtual environment support separately as `python3-venv`. Stop a continuous run with Ctrl+C.

## Commands

```sh
python main.py --help
python main.py --list-scenarios --list-faults --list-messages
python main.py --scenario normal
python main.py --scenario acceleration --duration 30
python main.py --scenario launch-control
python main.py --scenario endurance --duration 1200
python main.py --scenario endurance --time-scale 5
python main.py --scenario normal --decoded
python main.py --scenario autocross --seed 42
python main.py --scenario endurance --csv telemetry.csv
python main.py --scenario normal --fault bms@15
python main.py --scenario normal --drop-message 0x120@10:5
```

These single-line forms work in both shells. To split a command, use a backslash at the end of each continued Unix shell line or a PowerShell backtick at the end of each continued PowerShell line. Leave no trailing spaces. Quote a fault argument if your shell interprets its punctuation.

Voltage or current in the decoded console output is already scaled by the DBC. `--quiet` suppresses console frame printing and leaves event logs visible. `--log-level WARNING` hides informational events, and `--log-file logs/run.log` also saves logs. CSV includes one row per signal per transmitted frame, with simulated seconds, hex CAN ID, message name, signal, units and decoded numeric value. Its output directory is created as needed and an existing CSV at the specified path is replaced.

## Set up transports

**Console** works offline without any adapter. **Python virtual** uses `--backend virtual --channel ravens` and requires both bus instances in the same Python process. For two terminal processes use UDP or Linux vcan.

For **UDP** on one computer, start the receiver in one terminal and run the simulator from another:

```sh
python -m examples.udp_receiver --bind 127.0.0.1 --port 5005
python main.py --scenario normal --backend udp --host 127.0.0.1 --port 5005
```

For a Raspberry Pi or another LAN receiver, replace the receiver bind address with its LAN address or `0.0.0.0`, and set `--host` on the sender to the receiver's LAN IP. Allow inbound UDP on the chosen port in the receiver's firewall for the development network. The sender and receiver can run on different operating systems. UDP carries the original CAN data inside a simulator datagram. See the [packet format](DASHBOARD_INTEGRATION.md#udp-wire-format).

For **SocketCAN** on Linux, install iproute2 and can-utils with the distro package manager. Run these commands in separate terminals as appropriate:

```sh
./scripts/setup_vcan.sh
candump vcan0
python main.py --scenario autocross --backend socketcan --channel vcan0
python -m examples.python_receiver --channel vcan0
./scripts/remove_vcan.sh
```

Manual setup uses `sudo modprobe vcan`, `sudo ip link add dev vcan0 type vcan` and `sudo ip link set up dev vcan0`. The scripts also accept an interface name. Simulator operation leaves interfaces unchanged and needs no sudo on a normally configured vcan host. The simulator checks interface type through iproute2 before sending without physical authorization. SocketCAN bitrate is configured at the OS interface level. The CLI bitrate is used for occupancy estimation.

For a physical **isolated bench**, use the driver-specific channel and pass `--allow-physical-can`. Optional PCAN, Kvaser, SLCAN and Vector support goes through python-can. Install any adapter driver or additional driver dependencies required by its vendor. Physical acceleration above 1× is rejected. Keep the simulator disconnected from active vehicle networks.

## Configuration

Use a partial YAML file with `--vehicle-config` or `--config`. Nested vehicle parameters override the bundled values by key. If you override `message_rates` or `groups`, supply the complete desired mapping for that key. CLI options override YAML. Set the DBC path with `--dbc`. For example, save this as `practice.yaml`:

```yaml
vehicle:
  maximum_speed_kmh: 90
battery:
  initial_soc_percent: 70
```

```sh
python main.py --vehicle-config practice.yaml --scenario autocross --duration 30 --no-noise
```

Use `--time-scale 5` for five simulated seconds per wall-clock second. Duration, fault times and frame timestamps are always in simulated seconds. For full options and recovery tips see [troubleshooting](TROUBLESHOOTING.md).

| Simulator YAML key | Meaning |
| --- | --- |
| `scenario`, `backend`, `channel` | Driver profile, transport and optional adapter/interface name |
| `bitrate`, `host`, `port` | CAN nominal bitrate and UDP destination |
| `duration`, `time_scale`, `log_level` | Simulated seconds (null for continuous), simulation pace, logging threshold |
| `latch_safety_faults`, `diagnostics_during_shutdown` | Preserve critical shutdown until restart and control full telemetry after shutdown |
| `startup_times_s`, `track` | Scenario startup boundary times and track segments |
| `message_rates`, `groups` | DBC-name frequency in Hz (0 disables) and named dropout groups |
