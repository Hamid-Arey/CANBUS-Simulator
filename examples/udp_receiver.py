"""Receive versioned UDP CAN datagrams and decode them with the DBC."""

import argparse
import socket
from pathlib import Path

from simulator.can_bus import Frame
from simulator.constants import ROOT
from simulator.telemetry import load_database


def main() -> None:
    """Bind the selected local address and display known, well-formed frames."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bind", default="127.0.0.1", help="Local address, e.g. 0.0.0.0 for LAN")
    parser.add_argument("--port", type=int, default=5005)
    parser.add_argument("--dbc", type=Path, default=ROOT / "config/racecar.dbc")
    args = parser.parse_args()
    if not 1 <= args.port <= 65535:
        parser.error("port must be in 1..65535")
    try:
        db = load_database(args.dbc)
        family, kind, protocol, _, address = socket.getaddrinfo(
            args.bind, args.port, type=socket.SOCK_DGRAM
        )[0]
        with socket.socket(family, kind, protocol) as sock:
            sock.bind(address)
            sock.settimeout(0.2)
            print(f"Listening on {args.bind}:{args.port}", flush=True)
            while True:
                try:
                    packet, _ = sock.recvfrom(65535)
                    frame = Frame.from_udp(packet)
                    message = db.get_message_by_frame_id(frame.identifier)
                except (TimeoutError, KeyError, ValueError):
                    continue
                if len(frame.payload) == message.length:
                    print(
                        f"{frame.timestamp:9.3f}s #{frame.sequence} {message.name} "
                        f"{message.decode(frame.payload)}",
                        flush=True,
                    )
    except KeyboardInterrupt:
        pass
    except (OSError, ValueError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
