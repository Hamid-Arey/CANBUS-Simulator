import csv

from simulator.engine import Engine, Recording


def test_csv_records_decoded_units(config, db, tmp_path):
    engine = Engine(config, db)
    path = tmp_path / "capture.csv"
    with path.open("w", newline="", encoding="utf-8") as file:
        recorder = Recording(file, db)
        for frame in engine.frames_until(0):
            recorder.write(frame)
    with path.open(newline="", encoding="utf-8") as file:
        rows = list(csv.DictReader(file))
    assert any(row["signal"] == "VehicleSpeed" and row["unit"] == "km/h" for row in rows)
    assert any(row["signal"] == "StateOfCharge" and float(row["value"]) == 95 for row in rows)


def test_rates_and_fractional_deadlines(config, db):
    config.run["message_rates"]["SimulatorHeartbeat"] = 3
    frames = list(Engine(config, db).frames_until(1))
    speed = [frame.timestamp for frame in frames if frame.name == "VehicleDynamics"]
    heartbeat = [frame.timestamp for frame in frames if frame.name == "SimulatorHeartbeat"]
    assert speed == [i / 50 for i in range(51)]
    assert heartbeat == [0, 1 / 3, 2 / 3, 1]
