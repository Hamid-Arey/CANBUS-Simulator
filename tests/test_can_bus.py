from uuid import uuid4

import can
import pytest

from simulator.can_bus import Frame, open_transport


def test_virtual_loopback_and_close(config):
    channel = uuid4().hex
    config.run.update(backend="virtual", channel=channel)
    frame = Frame(0x123, b"\x11\x22", 0, 0)
    with can.Bus(interface="virtual", channel=channel, ignore_config=True) as receiver:
        with open_transport(config.run) as sender:
            sender.send(frame)
            message = receiver.recv(0.5)
            assert message.arbitration_id == frame.identifier
            assert not message.is_extended_id and not message.is_fd
            assert bytes(message.data) == frame.payload
        with pytest.raises(can.CanOperationError):
            sender.send(frame)


def test_udp_wire_format():
    frame = Frame(0x123, b"\x11\x22", 42, 1.25)
    packet = bytes.fromhex("01 0123 02 0000002a 3ff4000000000000 1122")
    assert frame.to_udp() == packet
    assert Frame.from_udp(packet) == frame
    for invalid in (packet[0:14], packet[:-1], packet + b"\x00", b"\x02" + packet[1:]):
        with pytest.raises(ValueError):
            Frame.from_udp(invalid)


def test_physical_requires_permission(config):
    config.run.update(backend="pcan", channel="PCAN_USBBUS1")
    with pytest.raises(ValueError, match="authorize"):
        with open_transport(config.run):
            pytest.fail("Opened a physical adapter without permission")
    config.run["time_scale"] = 2
    with pytest.raises(ValueError, match="Accelerated"):
        with open_transport(config.run, allow_physical=True):
            pytest.fail("Opened a physical adapter at an accelerated rate")
