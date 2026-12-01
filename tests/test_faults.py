from random import Random

import pytest

from simulator.engine import Engine
from simulator.faults import FaultManager, parse_fault


def test_duration_and_latch():
    faults = [parse_fault("bms@1:2"), parse_fault("cooling-pump@1:2")]
    manager = FaultManager(faults, True, Random(0))
    manager.update(0.99)
    assert not manager.active
    manager.update(1)
    assert len(manager.active) == 2
    manager.update(3)
    assert {fault.kind for fault in manager.active} == {"bms"}
    manager = FaultManager(faults, False, Random(0))
    manager.update(3)
    assert not manager.active


def test_targeted_dropout(config, db):
    faults = [parse_fault("0x120@1:1", dropout=True), parse_fault("packet-loss=all@2.1:0.5%1")]
    frames = list(Engine(config, db, faults).frames_until(3))
    assert not any(1 <= f.timestamp < 2 and f.identifier == 0x120 for f in frames)
    assert any(f.timestamp == 1.5 and f.identifier == 0x100 for f in frames)
    assert any(f.timestamp == 2 and f.identifier == 0x120 for f in frames)
    assert all(not 2.1 <= f.timestamp < 2.6 for f in frames)


def test_invalid_sensor_on_wire(config, db):
    faults = [parse_fault("invalid=BatteryTelemetry.StateOfCharge@0:1")]
    frames = list(Engine(config, db, faults).frames_until(1))
    battery = [f for f in frames if f.name == "BatteryTelemetry"]
    status = next(f for f in frames if f.name == "SafetyStatus")
    assert battery[0].payload[:2] == b"\xff\xff"
    assert battery[-1].payload[:2] != b"\xff\xff"
    assert (
        db.decode_message(status.identifier, status.payload, decode_choices=False)["SensorInvalid"]
        == 1
    )


def test_invalid_target_rejected(config, db):
    with pytest.raises(ValueError, match="Unknown CAN fault target"):
        Engine(config, db, [parse_fault("missing=0x999@1")])


def test_shutdown_wire_flags_and_diagnostics(config, db):
    config.run["diagnostics_during_shutdown"] = False
    engine = Engine(config, db, [parse_fault("emergency-shutdown@2")])
    frames = list(engine.frames_until(2.5))
    status = next(f for f in frames if f.timestamp == 2 and f.name == "SafetyStatus")
    flags = db.decode_message(status.identifier, status.payload, decode_choices=False)
    assert flags["EmergencyShutdown"] == flags["CriticalFault"] == 1
    assert flags["ShutdownCircuitClosed"] == 0
    assert not any(f.timestamp >= 2 and f.name == "MotorTelemetry" for f in frames)
    assert engine.vehicle.state.torque == 0 and engine.vehicle.state.speed > 0
