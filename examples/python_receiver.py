"""Receive and decode dashboard signals using python-can."""

import argparse
from pathlib import Path

import can

from simulator.constants import ROOT
from simulator.telemetry import load_database

DASHBOARD_MESSAGES = {
    "VehicleDynamics": ("VehicleSpeed",),
    "BatteryTelemetry": ("StateOfCharge", "PackVoltage", "PackCurrent"),
    "MotorTelemetry": ("MotorTemperature",),
    "LaunchControlStatus": ("LaunchState",),
    "SafetyStatus": None,  # All safety signals.
}


def main() -> None:
    """Listen until Ctrl+C, ignoring frames outside the supplied DBC."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--interface", default="socketcan", choices=("socketcan", "virtual"))
    parser.add_argument("--channel", help="Defaults to vcan0 or ravens")
    parser.add_argument("--dbc", type=Path, default=ROOT / "config/racecar.dbc")
    args = parser.parse_args()
    try:
        db = load_database(args.dbc)
        channel = args.channel or ("vcan0" if args.interface == "socketcan" else "ravens")
        with can.Bus(interface=args.interface, channel=channel, ignore_config=True) as bus:
            while True:
                frame = bus.recv(timeout=0.2)
                if frame is None or frame.is_extended_id or frame.is_fd or frame.is_error_frame:
                    continue
                try:
                    message = db.get_message_by_frame_id(frame.arbitration_id)
                except KeyError:
                    continue
                if message.name not in DASHBOARD_MESSAGES or len(frame.data) != message.length:
                    continue
                keys = DASHBOARD_MESSAGES[message.name]
                values = message.decode(frame.data)
                if keys:
                    values = {key: values[key] for key in keys}
                print(message.name, values)
    except KeyboardInterrupt:
        pass
    except (ValueError, OSError, can.CanError, ImportError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
