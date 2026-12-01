"""Fixed-step longitudinal EV model and central dashboard state."""

from dataclasses import dataclass
from math import tan, radians

from .battery import Battery
from .constants import GRAVITY
from .enums import LaunchState
from .faults import CRITICAL, FaultManager
from .motor import Motor
from .scenarios import Inputs
from .thermal import COMPONENTS, Thermal


@dataclass
class VehicleState:
    """Physical measurements and simulated control state."""

    inputs: Inputs = Inputs()
    speed: float = 0
    distance: float = 0
    acceleration: float = 0
    lateral: float = 0
    torque: float = 0
    requested_torque: float = 0
    mechanical_w: float = 0
    regen_request: float = 0
    ready: bool = False
    tractive: bool = False
    critical: bool = False
    limited: bool = False
    power_limited: bool = False
    derating: bool = False
    launch: LaunchState = LaunchState.DISABLED
    wheels: tuple[float, float, float, float] = (0, 0, 0, 0)
    lap: int = 1
    lap_start: float = 0
    previous_lap: float = 0
    best_lap: float = 0


class Vehicle:
    """Advance connected battery, thermal and mechanical states."""

    def __init__(self, specs: dict, track_length: float) -> None:
        self.specs = specs
        self.track_length = track_length
        self.state = VehicleState()
        self.battery = Battery(specs["battery"], specs["battery"]["initial_soc_percent"])
        self.battery.voltage = self.battery.open_voltage
        self.motor = Motor(specs["motor"])
        self.thermal = Thermal(specs["thermal"], specs["environment"]["ambient_temperature_c"])

    def set_inputs(self, inputs: Inputs, faults: FaultManager) -> None:
        """Refresh operating flags at a simulation boundary."""
        state = self.state
        if faults.latch and self.thermal.critical:
            faults.thermal_latched = True
        state.inputs = inputs
        state.critical = (
            any(faults.has(kind) for kind in CRITICAL)
            or self.thermal.critical
            or faults.thermal_latched
        )
        state.tractive = inputs.tractive and not state.critical
        state.ready = inputs.ready and state.tractive
        state.requested_torque = inputs.throttle * self.specs["motor"]["maximum_torque_nm"]
        state.regen_request = inputs.brake * self.specs["motor"]["regen_blend"]
        state.launch = (
            LaunchState.FAULT
            if state.critical and inputs.launch != LaunchState.DISABLED
            else inputs.launch
        )
        if not state.ready:
            state.torque = state.mechanical_w = 0
            state.limited = state.power_limited = state.derating = False

    def step(self, inputs: Inputs, faults: FaultManager, t: float, dt: float) -> None:
        """Integrate one interval starting at t with the boundary's sampled inputs."""
        self.set_inputs(inputs, faults)
        v, m, b = (self.specs[k] for k in ("vehicle", "motor", "battery"))
        s = self.state
        low_soc = faults.severity("low-soc", 5)
        if low_soc is not None:
            self.battery.soc = min(self.battery.soc, low_soc)
        torque_ratio = v["gear_reduction_ratio"] / v["wheel_radius_m"]
        angular_speed = s.speed * torque_ratio
        max_speed = v["maximum_speed_kmh"] / 3.6
        auxiliary = b["auxiliary_power_w"] if inputs.powered else 0
        discharge, charge = self.battery.power_limits(dt)
        drag = 0.5 * self.specs["environment"]["air_density_kg_m3"] * v["drag_area_m2"] * s.speed**2
        rolling = v["rolling_resistance_coefficient"] * v["mass_kg"] * GRAVITY
        brake_force = inputs.brake * v["maximum_braking_mps2"] * v["mass_kg"]
        torque = 0.0
        s.power_limited = False
        s.derating = s.ready and (
            self.thermal.torque_factor < 1 or self.battery.soc < b["low_soc_derating_percent"]
        )
        if s.ready and inputs.brake == 0:
            # Limit force near top speed without replacing resistance with a speed reset.
            force_limit = min(
                v["maximum_traction_force_n"],
                v["mass_kg"] * v["maximum_acceleration_mps2"] + drag + rolling,
                v["mass_kg"] * max(0, max_speed - s.speed) / dt + drag + rolling,
            )
            requested = min(
                s.requested_torque * self.thermal.torque_factor, force_limit / torque_ratio
            )
            torque = self.motor.drive_torque(
                requested, angular_speed, max(0, discharge - auxiliary)
            )
            s.power_limited = torque + 0.1 < requested
        elif s.ready and s.speed >= m["minimum_regen_speed_mps"] and charge > 0:
            # At low angular speed current losses can exceed recoverable shaft power.
            regen = min(
                m["maximum_regen_torque_nm"],
                brake_force * m["regen_blend"] / torque_ratio,
                (charge + auxiliary) / max(angular_speed * m["inverter_efficiency"], 0.001),
            )
            regen *= self.thermal.torque_factor
            if self.motor.powers(-regen, angular_speed)[1] < 0:
                torque = -regen
                brake_force -= regen * torque_ratio
        force = torque * torque_ratio - brake_force - drag - rolling
        speed = min(max_speed, max(0, s.speed + force / v["mass_kg"] * dt))
        travelled = (speed + s.speed) * 0.5 * dt
        previous_distance = s.distance
        s.distance += travelled
        s.acceleration = (speed - s.speed) / dt
        s.speed = speed
        s.torque = torque
        s.limited = s.ready and (
            s.derating or (inputs.brake == 0 and torque + 0.1 < s.requested_torque)
        )
        s.mechanical_w, dc, motor_loss, inverter_loss = self.motor.powers(torque, angular_speed)
        self.battery.step(dc + auxiliary, dt)
        losses = {
            "motor": motor_loss,
            "inverter": inverter_loss,
            "battery": self.battery.current**2 * b["internal_resistance_ohm"],
        }
        extra_heat = {n: faults.severity(f"{n}-overheat", 30000) or 0 for n in COMPONENTS}
        self.thermal.step(losses, dt, inputs.powered, faults.has("cooling-pump"), extra_heat)
        lateral = speed**2 * tan(radians(inputs.steer_deg)) / v["wheelbase_m"]
        bound = v["maximum_lateral_acceleration_mps2"]
        s.lateral = max(-bound, min(bound, lateral))
        spread = s.lateral / max(speed, 0.1) * v["track_width_m"] / 2
        slip = v["wheel_slip_fraction"] * max(0, torque) / m["maximum_torque_nm"]
        s.wheels = tuple(
            max(0, speed * (1 + axle_slip) + direction * spread)
            for axle_slip in (0, slip)
            for direction in (-1, 1)
        )
        lap = int(s.distance / self.track_length) + 1
        while s.lap < lap:
            fraction = (s.lap * self.track_length - previous_distance) / travelled
            crossing = t + dt * fraction
            s.previous_lap = crossing - s.lap_start
            s.best_lap = min(s.best_lap or s.previous_lap, s.previous_lap)
            s.lap_start = crossing
            s.lap += 1
