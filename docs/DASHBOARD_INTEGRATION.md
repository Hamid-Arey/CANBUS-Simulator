# Dashboard integration

Use the same development DBC on both ends. Carry firmware and production protocol selections separately from the simulator's temporary definitions.

## Receive Python CAN or UDP

Install `requirements.txt` in your dashboard development environment. Install PySide6 independently if you are building a Qt dashboard.

```sh
python -m pip install -r requirements.txt
python -m pip install PySide6
python -m examples.decode_message 0x100 "68 10 83 FF FA 00 00"
```

On Linux, set up `vcan0` as described in the [user guide](USER_GUIDE.md), start
`python -m examples.python_receiver --channel vcan0`, then run
`python main.py --scenario normal --backend socketcan --channel vcan0`.
The receiver demonstrates VehicleSpeed, StateOfCharge, PackVoltage, PackCurrent,
MotorTemperature, LaunchState and the SafetyStatus flags.

On other platforms or across separate computers, run
`python -m examples.udp_receiver --bind 0.0.0.0 --port 5005` on the receiving host.
Run `python main.py --scenario normal --backend udp --host 192.168.1.50 --port 5005`
with the receiver's actual IP in place of the example address. For local-only testing use
`127.0.0.1` on both sides.

For same-process tests, open a python-can virtual receiver on channel `ravens` and an engine transport on the same channel within the interpreter. Start the receiver before publishing. Each program launched from a separate terminal has its own virtual bus registry.

## Qt widget updates and freshness

Open the CAN or UDP receiver in a worker thread. Read with a short socket or bus timeout so the worker can check a shutdown event. Decode with `load_database(...)`, then use `db.get_message_by_frame_id(id)` and `message.decode(payload, decode_choices=False)`. Validate the DLC and unknown IDs. Emit the resulting dictionary and local monotonic receipt time via a Qt signal. Connect it to a slot owned by the GUI thread. A GUI-side timer can redraw at 20–30 Hz from a latest-value cache to avoid queueing a widget update per frame.

```python
from threading import Event
from time import monotonic

from PySide6.QtCore import QThread, Signal


class CanReader(QThread):
    sample = Signal(str, dict, float)
    failed = Signal(str)

    def __init__(self, open_bus, db):
        super().__init__()
        self.open_bus = open_bus
        self.db = db
        self.stop_requested = Event()

    def run(self):
        import can

        try:
            with self.open_bus() as bus:
                while not self.stop_requested.is_set():
                    frame = bus.recv(timeout=0.1)
                    if frame is None or frame.is_extended_id or frame.is_fd or frame.is_error_frame:
                        continue
                    try:
                        message = self.db.get_message_by_frame_id(frame.arbitration_id)
                    except KeyError:
                        continue
                    if len(frame.data) == message.length:
                        values = message.decode(frame.data, decode_choices=False)
                        self.sample.emit(message.name, values, monotonic())
        except (OSError, ValueError, can.CanError) as exc:
            self.failed.emit(str(exc))
```

Pass `lambda: can.Bus(interface="socketcan", channel="vcan0")` for `open_bus`.
Connect `sample` to a widget controller slot that stores `latest[name] = (values, receipt_time)`.
On close, call `reader.stop_requested.set()` and `reader.wait()`. For UDP use the same Qt
signal pattern with the receive loop in the UDP example. When traffic is very fast, coalesce
samples in the worker or protect a shared latest-value cache with a lock and poll it on the GUI
timer.

Map VehicleSpeed to the speed label or dial, StateOfCharge to the battery bar, temperatures to the thermal page, and SafetyStatus bits to warning indicators. Use numeric launch codes for state tests and friendly labels for display. Use `SensorInvalid` and the 655.35% SOC sentinel to show unavailable readings. Track freshness per message with local monotonic time. A starting threshold is three actual periods with at least 100 ms margin. Adjust for host load and simulator time scale. Never use a default false warning for a frame you have not received.

## UDP wire format

UDP carries simulated CAN data between applications. It provides no electrical CAN signaling and UDP delivery and ordering are not guaranteed. Datagrams have no authentication or session ID. Use a trusted development network and a single configured sender.

Fields are in network byte order. The original little-endian DBC payload is copied verbatim.
One packet is 16 + DLC bytes and has Python header format `!BHBId`.

| Byte offset | Width | Field |
| --- | --- | --- |
| 0 | 1 | Protocol version, currently 1 |
| 1 | 2 | Unsigned CAN ID, 0 through 0x7FF |
| 3 | 1 | Unsigned DLC, 0 through 8 |
| 4 | 4 | Unsigned sequence, starts at zero and wraps at 2³² |
| 8 | 8 | IEEE-754 binary64 simulation timestamp in seconds |
| 16 | DLC | Classical CAN data |

The sequence counts transmitted frames across IDs. Scheduled suppression gives gaps in timestamps for those IDs; UDP loss can also give gaps in sequence. Reject unsupported versions and invalid lengths. If tracking ordering, treat a new run as a sequence reset and handle wraparound. Use local receive time for stale detection.

## Crank Storyboard and Lua

1. Run a Linux CAN receiver or UDP receiver alongside the dashboard. Use its DBC to translate raw frames into physical values. Forward selected values via the team's existing bridge using Storyboard IO events or the integration supported by its target runtime. Use a periodic bridge event or the project's timer to update message freshness.
2. Give the bridge and Designer project matching event names, payload field names, numeric types and channel configuration. Bind event actions to a Lua handler that updates Designer variables for labels, gauges and warning icons.
3. Replace the example paths, event context adapter and clock with the corresponding project elements. The Lua handler below expects an adapter that calls it with the DBC message name, a numeric decoded table and monotonic seconds. It uses Storyboard's documented `gre.set_data` to update model variables. [Storyboard Lua API](https://resources.cranksoftware.com/cranksoftware/docs/html/ch02s11.html)
4. Keep decoding in the bridge and UI writes on the dashboard event path. If you need to implement the bridge adapter, use the SDK documentation for the project's runtime and Storyboard IO configuration. [Crank runtime integration](https://docs.cranksoftware.com/knowledge-base/working-with-events-and-application-data-in-a-storyboard-rtos-real-time-executable-environment)

```lua
local last_seen = {}
local launch = {
    [0] = "Disabled", [1] = "Standby", [2] = "Armed",
    [3] = "Active", [4] = "Completed", [5] = "Fault"
}
local timeouts = {VehicleDynamics = 0.15, BatteryTelemetry = 0.4,
                  SafetyStatus = 0.2, LaunchControlStatus = 0.2}

function apply_decoded_can(name, fields, now)
    last_seen[name] = now
    local data = {}
    if name == "VehicleDynamics" then
        data["dash.speed_kmh"] = fields.VehicleSpeed
    elseif name == "BatteryTelemetry" then
        data["dash.soc_valid"] = fields.StateOfCharge <= 100 and 1 or 0
        data["dash.soc_text"] = fields.StateOfCharge <= 100
            and string.format("%.1f%%", fields.StateOfCharge) or "--"
    elseif name == "SafetyStatus" then
        data["dash.bms_warning"] = fields.BMSFault
        data["dash.imd_warning"] = fields.IMDFault
        data["dash.critical_warning"] = fields.CriticalFault
        data["dash.sensor_invalid"] = fields.SensorInvalid
    elseif name == "LaunchControlStatus" then
        data["dash.launch_text"] = launch[fields.LaunchState] or "Unknown"
    else
        return
    end
    gre.set_data(data)
end

function refresh_can_freshness(now)
    local data = {}
    for name, timeout in pairs(timeouts) do
        local stale = last_seen[name] == nil or now - last_seen[name] > timeout
        data["dash.stale_" .. name] = stale and 1 or 0
    end
    gre.set_data(data)
end
```

Bind each stale flag to the corresponding warning or unavailable visual in Designer. Use
a periodic callback even if the receiver stops delivering frames. Run the `missing-messages`,
`invalid-sensors` and `emergency-shutdown` scenarios while validating the mappings.
