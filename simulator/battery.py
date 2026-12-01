"""Resistive pack model with state-of-charge and current limits."""

from dataclasses import dataclass
from math import sqrt


@dataclass
class Battery:
    """Track stored energy and terminal electrical measurements."""

    specs: dict
    soc: float
    voltage: float = 0
    current: float = 0
    consumed_kwh: float = 0
    recovered_kwh: float = 0

    @property
    def open_voltage(self) -> float:
        """Approximate an open-circuit voltage curve."""
        return self.specs["nominal_voltage_v"] * (0.87 + 0.20 * self.soc / 100)

    @property
    def remaining_kwh(self) -> float:
        """Return estimated stored energy."""
        return self.specs["capacity_kwh"] * self.soc / 100

    def power_limits(self, dt: float) -> tuple[float, float]:
        """Return maximum terminal discharge and charge power in watts."""
        spec = self.specs
        voltage, resistance = self.open_voltage, spec["internal_resistance_ohm"]
        derating = min(
            1,
            max(
                0,
                (self.soc - spec["low_soc_cutoff_percent"])
                / (spec["low_soc_derating_percent"] - spec["low_soc_cutoff_percent"]),
            ),
        )
        discharge = spec["maximum_discharge_current_a"] * derating
        if resistance:
            discharge = min(discharge, voltage / (2 * resistance))
        charge = spec["maximum_charge_current_a"] * min(1, max(0, (100 - self.soc) / 3))
        # Stored energy uses open-circuit power. Terminal power differs by I²R.
        charge = min(charge, (spec["capacity_kwh"] - self.remaining_kwh) * 3.6e6 / (voltage * dt))
        discharge = min(discharge, self.remaining_kwh * 3.6e6 / (voltage * dt))
        return discharge * (voltage - resistance * discharge), charge * (
            voltage + resistance * charge
        )

    def step(self, requested_w: float, dt: float) -> None:
        """Apply bounded terminal power and integrate chemical energy."""
        discharge, charge = self.power_limits(dt)
        power = min(discharge, max(-charge, requested_w))
        voltage, resistance = self.open_voltage, self.specs["internal_resistance_ohm"]
        # Rationalized low-current root of P = (OCV - I*R)*I also works at R=0.
        self.current = 2 * power / (voltage + sqrt(max(0, voltage**2 - 4 * resistance * power)))
        self.voltage = voltage - self.current * resistance
        chemical_kwh = voltage * self.current * dt / 3.6e6
        self.soc = min(100, max(0, self.soc - chemical_kwh / self.specs["capacity_kwh"] * 100))
        terminal_kwh = self.voltage * self.current * dt / 3.6e6
        self.consumed_kwh += max(0, terminal_kwh)
        self.recovered_kwh += max(0, -terminal_kwh)
