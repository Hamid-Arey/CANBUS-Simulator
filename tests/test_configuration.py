from pathlib import Path

import pytest

from simulator.configuration import load_configuration


def test_defaults_and_overrides(tmp_path):
    run = tmp_path / "custom.yaml"
    run.write_text("duration: 5\nbackend: udp\n", encoding="utf-8")
    config = load_configuration(run, overrides={"duration": 10, "seed": 73, "no_noise": True})
    assert config.run["duration"] == 10
    assert config.run["backend"] == "udp"
    assert config.car["simulation"]["random_seed"] == 73
    assert not config.car["simulation"]["sensor_noise_enabled"]


def test_invalid_value(tmp_path):
    vehicle = tmp_path / "vehicle.yaml"
    vehicle.write_text("vehicle: {mass_kg: -10}\n", encoding="utf-8")
    with pytest.raises(ValueError, match="vehicle.mass_kg"):
        load_configuration(vehicle=vehicle)
    with pytest.raises(ValueError, match="Cannot read configuration"):
        load_configuration(Path("missing.yaml"))
