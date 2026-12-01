from random import Random

from simulator.faults import FaultManager
from simulator.scenarios import Inputs
from simulator.thermal import Thermal
from simulator.vehicle import Vehicle


def test_cooling_and_thresholds(config):
    spec = config.car["thermal"]
    cooled, failed = Thermal(spec, 22), Thermal(spec, 22)
    losses = {"motor": 7000, "inverter": 2500, "battery": 1000}
    for _ in range(1800):
        cooled.step(losses, 0.1, True)
        failed.step(losses, 0.1, True, pump_failure=True)
    assert 22 < cooled.temperatures["motor"] < failed.temperatures["motor"]
    assert cooled.pump
    assert failed.warning
    cooled.temperatures["motor"] = 100
    assert 0 < cooled.torque_factor < 1
    cooled.temperatures["motor"] = 120
    assert cooled.critical and cooled.torque_factor == 0


def test_derating_reduces_shaft_power_and_critical_latches(config):
    faults = FaultManager([], True, Random(0))
    car = Vehicle(config.car, 420)
    car.state.speed = 15
    car.step(Inputs(throttle=1), faults, 0, 0.01)
    unrestricted = car.state.mechanical_w
    car.thermal.temperatures["motor"] = 106
    car.step(Inputs(throttle=1), faults, 0.01, 0.01)
    assert 0 < car.state.mechanical_w < unrestricted
    car.thermal.temperatures["motor"] = 116
    car.step(Inputs(throttle=1), faults, 0.02, 0.01)
    assert car.state.critical and car.state.torque == 0
    car.thermal.temperatures["motor"] = 22
    car.step(Inputs(throttle=1), faults, 0.03, 0.01)
    assert car.state.critical
