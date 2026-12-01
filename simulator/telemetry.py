"""Map physical state to DBC signals and encode Classical CAN payloads."""

from pathlib import Path
from random import Random

import cantools
from cantools.database.errors import Error

from .faults import FaultManager
from .vehicle import Vehicle

DIAGNOSTICS = {"VehicleStatus", "SafetyStatus", "BMSStatus", "SimulatorHeartbeat"}


def load_database(path: Path) -> cantools.database.Database:
    """Load a strict little-endian Classical CAN DBC."""
    try:
        db = cantools.database.load_file(path, database_format="dbc")
    except (OSError, UnicodeError, Error) as exc:
        raise ValueError(f"Cannot load DBC {path}: {exc}") from exc
    ids = set()
    names = set()
    for message in db.messages:
        if (
            message.is_extended_frame
            or message.is_fd
            or message.is_multiplexed()
            or not 0 <= message.frame_id <= 0x7FF
            or not 0 <= message.length <= 8
            or message.frame_id in ids
            or message.name in names
            or any(signal.byte_order != "little_endian" for signal in message.signals)
        ):
            raise ValueError(
                f"Unsupported DBC message {message.name}; use unique standard CAN IDs, "
                "up to 8 bytes, and little-endian non-multiplexed signals"
            )
        ids.add(message.frame_id)
        names.add(message.name)
    return db


class Telemetry:
    """Take a consistent snapshot and apply seeded measurement noise."""

    def __init__(self, vehicle: Vehicle, rng: Random) -> None:
        self.vehicle = vehicle
        self.rng = rng

    def snapshot(self, t: float, tick: int, faults: FaultManager) -> dict[str, dict]:
        """Return converted physical values, keyed by DBC message name."""
        v, s, b, thermal = (
            self.vehicle,
            self.vehicle.state,
            self.vehicle.battery,
            self.vehicle.thermal,
        )
        sim = v.specs["simulation"]
        spec = v.specs["battery"]
        invalid = faults.has("invalid") or faults.has("spike") or faults.has("stuck")

        def noise(value: float, key: str) -> float:
            return value + (self.rng.gauss(0, sim[key]) if sim["sensor_noise_enabled"] else 0)

        def temp(value: float) -> float:
            return noise(value, "temperature_noise_c")

        motor, inverter, battery = (
            temp(thermal.temperatures[n]) for n in ("motor", "inverter", "battery")
        )
        current = noise(b.current, "current_noise_a") if b.current else 0
        cell = b.voltage / spec["series_cells"]
        cell_spread = spec["cell_voltage_spread_v"]
        temp_spread = spec["cell_temperature_spread_c"]
        battery_warning = thermal.temperatures["battery"] >= thermal.specs["battery"]["warning_c"]
        bms = faults.has("bms")
        return {
            "VehicleDynamics": dict(
                VehicleSpeed=noise(s.speed * 3.6, "speed_noise_kmh") if s.speed else 0,
                LongitudinalAcceleration=s.acceleration,
                LateralAcceleration=s.lateral,
                Stationary=s.speed < 0.05,
            ),
            "DriverInputs": dict(
                Accelerator=s.inputs.throttle * 100,
                Brake=s.inputs.brake * 100,
                BrakePressure=s.inputs.brake * v.specs["vehicle"]["maximum_brake_pressure_bar"],
                SteeringAngle=s.inputs.steer_deg,
                RequestedTorque=s.requested_torque,
                RegenRequest=s.regen_request * 100,
            ),
            "VehicleStatus": dict(
                Powered=s.inputs.powered,
                TractiveActive=s.tractive,
                ReadyToDrive=s.ready,
                VehicleFault=s.critical,
                TorqueDerating=s.derating,
                ThermalWarning=thermal.warning,
                DriveMode=s.inputs.mode if s.ready else 0,
            ),
            "MotorTelemetry": dict(
                MotorTorque=s.torque,
                MotorPower=s.mechanical_w / 1000,
                MotorTemperature=motor,
                MotorEnabled=s.ready,
                MotorFault=faults.has("motor"),
                TorqueLimited=s.limited,
            ),
            "InverterTelemetry": dict(
                InverterTemperature=inverter,
                DCBusVoltage=b.voltage if s.tractive else 0,
                DCCurrent=current if s.tractive else 0,
                InverterEnabled=s.tractive,
                InverterFault=faults.has("inverter"),
                PowerLimited=s.power_limited,
            ),
            "BatteryTelemetry": dict(
                StateOfCharge=b.soc,
                PackVoltage=b.voltage,
                PackCurrent=current,
                ElectricalPower=b.voltage * current / 1000,
            ),
            "BatteryCellTelemetry": dict(
                MinCellVoltage=cell - cell_spread,
                MaxCellVoltage=cell + cell_spread,
                AvgCellVoltage=cell,
                MinCellTemperature=battery - temp_spread,
                MaxCellTemperature=battery + temp_spread,
                AvgCellTemperature=battery,
            ),
            "BMSStatus": dict(
                BMSFault=bms,
                LowCharge=b.soc <= spec["low_soc_derating_percent"],
                ChargeLimited=b.soc > 97 or not spec["maximum_charge_current_a"],
                BatteryThermalWarning=battery_warning,
                SensorInvalid=invalid,
            ),
            "WheelSpeeds": dict(
                zip(
                    ("FrontLeftSpeed", "FrontRightSpeed", "RearLeftSpeed", "RearRightSpeed"),
                    (speed * 3.6 for speed in s.wheels),
                )
            ),
            "CoolingTelemetry": dict(
                CoolantTemperature=temp(thermal.coolant),
                PumpOn=thermal.pump,
                FanOn=thermal.fan,
                CoolingFault=faults.has("cooling-pump"),
            ),
            "SafetyStatus": dict(
                BMSFault=bms,
                IMDFault=faults.has("imd"),
                BrakePlausibilityFault=faults.has("brake"),
                AcceleratorPlausibilityFault=faults.has("accelerator"),
                ShutdownCircuitClosed=s.inputs.powered and not s.critical,
                EmergencyShutdown=faults.has("emergency-shutdown"),
                CriticalFault=s.critical,
                SensorInvalid=invalid,
            ),
            "RaceTelemetry": dict(LapNumber=s.lap, SessionTime=t, Distance=s.distance),
            "LaunchControlStatus": dict(LaunchState=s.launch),
            "SimulatorHeartbeat": dict(ProtocolVersion=1, Tick=tick % (2**32)),
            "BatteryEnergy": dict(
                EnergyRemaining=b.remaining_kwh,
                EnergyConsumed=b.consumed_kwh,
                EnergyRecovered=b.recovered_kwh,
            ),
            "LapHistory": dict(
                LapTime=t - s.lap_start, PreviousLapTime=s.previous_lap, BestLapTime=s.best_lap
            ),
        }


def encode(message: cantools.database.can.Message, values: dict, faults: FaultManager) -> bytes:
    """Bound physical values by the DBC before its scaling and quantization."""
    bounded = {}
    for signal in message.signals:
        name = signal.name
        qualified = f"{message.name}.{name}"
        raw_min = -(1 << (signal.length - 1)) if signal.is_signed else 0
        raw_max = (1 << (signal.length - signal.is_signed)) - 1
        bounds = sorted(
            (raw_min * signal.scale + signal.offset, raw_max * signal.scale + signal.offset)
        )
        lo = bounds[0] if signal.minimum is None else max(bounds[0], signal.minimum)
        hi = bounds[1] if signal.maximum is None else min(bounds[1], signal.maximum)
        value = values[name]
        # Normal SOC is physical 0–100%. The DBC reserves its maximum for invalid data.
        if qualified == "BatteryTelemetry.StateOfCharge":
            value = min(100, max(0, value))
        bounded[name] = min(hi, max(lo, faults.corrupt(qualified, value, hi)))
    try:
        return message.encode(bounded)
    except (Error, ValueError, OverflowError) as exc:
        raise ValueError(f"Cannot encode {message.name}: {exc}") from exc
