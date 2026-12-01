from random import Random

import pytest

from simulator.faults import Fault, FaultManager
from simulator.scenarios import Inputs
from simulator.vehicle import Vehicle


def test_accelerate_and_brake(config):
    car = Vehicle(config.car, 420)
    faults = FaultManager([], True, Random(0))
    for index in range(1500):
        car.step(Inputs(1), faults, index / 100, 0.01)
    assert car.state.speed * 3.6 == pytest.approx(120)
    assert car.state.distance > 200
    distance = car.state.distance
    for index in range(1000):
        car.step(Inputs(brake=1), faults, 15 + index / 100, 0.01)
        assert 0 <= car.state.speed <= 120 / 3.6
    assert car.state.speed == 0
    assert car.state.distance > distance
    assert car.battery.recovered_kwh > 0


def test_shutdown_coasts(config):
    car = Vehicle(config.car, 420)
    faults = FaultManager([Fault("emergency-shutdown", 1)], True, Random(0))
    for index in range(100):
        car.step(Inputs(1), faults, index / 100, 0.01)
    before = car.state.speed
    faults.update(1)
    car.step(Inputs(1), faults, 1, 0.01)
    assert 0 < car.state.speed < before
    assert car.state.torque == 0
    assert not car.state.tractive
    assert not car.state.ready


def test_full_battery_uses_mechanical_braking(config):
    car = Vehicle(config.car, 420)
    car.battery.soc = 100
    car.state.speed = 12
    faults = FaultManager([], True, Random(0))
    car.step(Inputs(brake=0.5), faults, 0, 0.01)
    assert car.state.speed < 12
    assert car.state.torque == 0
    assert car.battery.current >= 0
