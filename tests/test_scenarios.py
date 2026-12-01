import pytest

from simulator.engine import Engine
from simulator.enums import LaunchState
from simulator.scenarios import SCENARIOS


@pytest.mark.parametrize("scenario", SCENARIOS)
def test_scenarios_run(config, db, scenario):
    config.run["scenario"] = scenario
    engine = Engine(config, db)
    assert list(engine.frames_until(15))
    assert engine.vehicle.state.speed >= 0
    if scenario == "regenerative-braking":
        assert engine.vehicle.battery.recovered_kwh > 0
    if scenario in {"emergency-shutdown", "bms-fault", "imd-fault", "overheating"}:
        assert engine.vehicle.state.critical


def test_launch_order(config, db):
    config.run["scenario"] = "launch-control"
    engine = Engine(config, db)
    seen = []
    for frame in engine.frames_until(14):
        if frame.name == "LaunchControlStatus":
            value = LaunchState(frame.payload[0])
            if not seen or seen[-1] != value:
                seen.append(value)
    assert seen == [
        LaunchState.STANDBY,
        LaunchState.ARMED,
        LaunchState.ACTIVE,
        LaunchState.COMPLETED,
        LaunchState.STANDBY,
    ]


def test_startup_flags(config, db):
    config.run["scenario"] = "startup"
    status = {
        frame.timestamp: db.decode_message(frame.identifier, frame.payload, decode_choices=False)
        for frame in Engine(config, db).frames_until(5)
        if frame.name == "VehicleStatus" and frame.timestamp in (0, 1, 3, 5)
    }
    fields = ("Powered", "TractiveActive", "ReadyToDrive")
    assert [tuple(status[t][field] for field in fields) for t in (0, 1, 3, 5)] == [
        (0, 0, 0),
        (1, 0, 0),
        (1, 1, 0),
        (1, 1, 1),
    ]


def test_endurance_laps_and_seed(config, db):
    config.run["scenario"] = "endurance"
    config.car["simulation"]["sensor_noise_enabled"] = True
    first, second = Engine(config, db), Engine(config, db)
    assert list(first.frames_until(35)) == list(second.frames_until(35))
    state = first.vehicle.state
    assert state.lap > 1 and state.best_lap <= state.previous_lap
    assert first.vehicle.battery.soc < config.car["battery"]["initial_soc_percent"]
