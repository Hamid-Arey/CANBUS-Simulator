"""Console, python-can and versioned UDP transports for Classical CAN."""

import json
import socket
import struct
import subprocess
import sys
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Iterator, Protocol

import can

UDP_VERSION = 1
UDP_HEADER = struct.Struct("!BHBId")


@dataclass(frozen=True)
class Frame:
    """Classical CAN frame with simulator transport metadata."""

    identifier: int
    payload: bytes
    sequence: int
    timestamp: float
    name: str = ""
    decoded: dict | None = None

    def to_udp(self) -> bytes:
        """Serialize a network-order header followed by original CAN data."""
        return (
            UDP_HEADER.pack(
                UDP_VERSION, self.identifier, len(self.payload), self.sequence, self.timestamp
            )
            + self.payload
        )

    @classmethod
    def from_udp(cls, packet: bytes) -> "Frame":
        """Validate a version 1 datagram and return its frame."""
        if len(packet) < UDP_HEADER.size:
            raise ValueError("Truncated UDP CAN header")
        version, identifier, length, sequence, timestamp = UDP_HEADER.unpack_from(packet)
        if (
            version != UDP_VERSION
            or identifier > 0x7FF
            or length > 8
            or len(packet) != UDP_HEADER.size + length
            or not 0 <= timestamp < float("inf")
        ):
            raise ValueError("Invalid UDP CAN datagram")
        return cls(identifier, packet[UDP_HEADER.size :], sequence, timestamp)


class Transport(Protocol):
    """Send a frame through the selected transport."""

    def send(self, frame: Frame) -> None:
        """Transmit one frame."""


@dataclass
class Console:
    """Write one timestamped line per frame."""

    quiet: bool = False
    decoded: bool = False

    def send(self, frame: Frame) -> None:
        """Print the original payload and optional decoded engineering values."""
        if not self.quiet:
            line = (
                f"{frame.timestamp:10.3f}s  {frame.identifier:03X} "
                f"[{len(frame.payload)}] {frame.payload.hex(' ').upper()}"
            )
            if self.decoded:
                line += f"  {frame.name} {frame.decoded}"
            print(line)


@dataclass
class CanTransport:
    """Wrap a python-can bus opened by the transport context manager."""

    bus: can.BusABC

    def send(self, frame: Frame) -> None:
        """Construct a standard Classical CAN data frame."""
        self.bus.send(
            can.Message(
                arbitration_id=frame.identifier,
                data=frame.payload,
                is_extended_id=False,
                check=True,
            ),
            timeout=0.1,
        )


@dataclass
class UdpTransport:
    """Send one datagram per frame."""

    sock: socket.socket
    destination: tuple

    def send(self, frame: Frame) -> None:
        """Transmit the original CAN payload inside the versioned datagram."""
        self.sock.sendto(frame.to_udp(), self.destination)


def is_virtual_socketcan(channel: str) -> bool:
    """Confirm Linux reports a vcan link before treating it as virtual."""
    if sys.platform != "linux":
        return False
    try:
        result = subprocess.run(
            ["ip", "-details", "-json", "link", "show", "dev", channel],
            check=True,
            capture_output=True,
            text=True,
            timeout=3,
        )
        links = json.loads(result.stdout)
        return len(links) == 1 and links[0].get("linkinfo", {}).get("info_kind") == "vcan"
    except (OSError, subprocess.SubprocessError, ValueError):
        return False


@contextmanager
def open_transport(
    settings: dict, *, allow_physical: bool = False, quiet: bool = False, decoded: bool = False
) -> Iterator[Transport]:
    """Open a transport and close its resources on exit."""
    backend = settings["backend"]
    channel = settings["channel"]
    if backend == "console":
        yield Console(quiet, decoded)
        return
    if backend == "udp":
        addresses = socket.getaddrinfo(settings["host"], settings["port"], type=socket.SOCK_DGRAM)
        family, kind, protocol, _, destination = addresses[0]
        with socket.socket(family, kind, protocol) as sock:
            yield UdpTransport(sock, destination)
        return
    if backend == "socketcan":
        if sys.platform != "linux":
            raise ValueError("SocketCAN requires Linux; use UDP or console on this platform")
        channel = channel or "vcan0"
    elif backend == "virtual":
        channel = channel or "ravens"
    elif not channel:
        raise ValueError(f"Specify --channel for {backend}; consult your adapter documentation")
    physical = backend != "virtual" and (
        backend != "socketcan" or not is_virtual_socketcan(channel)
    )
    if physical and not allow_physical:
        raise ValueError(
            "CAN channel could be physical. Use a verified vcan link or explicitly "
            "authorize an isolated bench adapter with --allow-physical-can"
        )
    if physical and settings["time_scale"] > 1:
        raise ValueError("Accelerated transmission is restricted to virtual transports")
    options = {"bitrate": settings["bitrate"]} if backend not in ("socketcan", "virtual") else {}
    if backend in ("kvaser", "vector"):
        if not channel.isascii() or not channel.isdecimal():
            raise ValueError(f"--channel for {backend} must be a nonnegative channel index")
        channel = int(channel)
    with can.Bus(interface=backend, channel=channel, ignore_config=True, **options) as bus:
        yield CanTransport(bus)
