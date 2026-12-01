from simulator.battery import Battery


def test_pack_discharge_and_charge(config):
    spec = config.car["battery"]
    pack = Battery(spec, 80)
    ocv = pack.open_voltage
    pack.step(1e6, 1)
    assert pack.voltage < ocv
    assert 0 < pack.current <= spec["maximum_discharge_current_a"] + 1e-9
    assert pack.soc < 80
    before = pack.soc
    ocv = pack.open_voltage
    pack.step(-1e6, 1)
    assert pack.voltage > ocv
    assert -spec["maximum_charge_current_a"] - 1e-9 <= pack.current < 0
    assert pack.soc > before
    assert pack.recovered_kwh > 0


def test_empty_and_full_pack(config):
    pack = Battery(config.car["battery"], 0)
    pack.step(1e6, 100)
    assert pack.current == pack.soc == 0
    pack.soc = 99.9
    pack.step(-1e6, 1000)
    assert 99.9 < pack.soc <= 100
    pack.soc = 100
    pack.step(-1e6, 1)
    assert pack.current == 0
