import pytest

from scripts.generate_protocol import render
from simulator.constants import ROOT


def test_protocol_layout_and_document(config, db):
    identifiers = {message.frame_id for message in db.messages}
    assert len(identifiers) == len(db.messages) == 16
    assert set(config.run["message_rates"]) == {message.name for message in db.messages}
    for message in db.messages:
        assert not message.is_extended_frame and not message.is_fd
        assert 0 <= message.frame_id <= 0x7FF
        assert 0 < message.length <= 8
        assert all(signal.byte_order == "little_endian" for signal in message.signals)
        assert all("rpm" not in signal.name.lower() for signal in message.signals)
    assert (ROOT / "docs/CAN_PROTOCOL.md").read_text(encoding="utf-8") == render()


def test_dbc_signed_scaling_and_enum(db):
    message = db.get_message_by_name("VehicleDynamics")
    payload = message.encode(
        dict(VehicleSpeed=42, LongitudinalAcceleration=-1.25, LateralAcceleration=2.5, Stationary=0)
    )
    assert payload.hex() == "681083fffa0000"
    values = message.decode(payload, decode_choices=False)
    assert values["LongitudinalAcceleration"] == pytest.approx(-1.25)
    launch = db.get_message_by_name("LaunchControlStatus")
    assert str(launch.decode(launch.encode({"LaunchState": 2}))["LaunchState"]) == "Armed"
