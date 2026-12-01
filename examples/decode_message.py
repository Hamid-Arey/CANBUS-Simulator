"""Decode one hexadecimal Classical CAN frame using the development DBC."""

import argparse
from pathlib import Path

from simulator.constants import ROOT
from simulator.telemetry import load_database


def main() -> None:
    """Parse a CAN identifier and dump its physical values."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("identifier", type=lambda value: int(value, 0))
    parser.add_argument("payload", help='Hexadecimal data, for example "00 00 00 00 00 00 01"')
    parser.add_argument("--dbc", type=Path, default=ROOT / "config/racecar.dbc")
    args = parser.parse_args()
    try:
        message = load_database(args.dbc).get_message_by_frame_id(args.identifier)
        data = bytes.fromhex(args.payload)
        if len(data) != message.length:
            raise ValueError(f"{message.name} requires {message.length} bytes")
        print(message.name, message.decode(data))
    except (KeyError, ValueError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
