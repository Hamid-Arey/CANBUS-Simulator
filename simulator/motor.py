"""Motor operating limits and electrical conversion."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Motor:
    """Convert requested torque to mechanical and DC power."""

    specs: dict

    def powers(self, torque: float, angular_speed: float) -> tuple[float, float, float, float]:
        """Return mechanical power, DC demand, motor loss and inverter loss in watts."""
        mechanical = torque * angular_speed
        motor_loss = abs(mechanical) * (1 / self.specs["efficiency"] - 1)
        motor_loss += torque**2 * self.specs["copper_loss_w_per_nm_squared"]
        converted = mechanical + motor_loss
        efficiency = self.specs["inverter_efficiency"]
        dc = converted / efficiency if converted >= 0 else converted * efficiency
        return mechanical, dc, motor_loss, dc - converted

    def drive_torque(self, requested: float, angular_speed: float, available: float) -> float:
        """Bound torque by shaft power and available DC power, including stall losses."""
        maximum = min(requested, self.specs["maximum_power_kw"] * 1000 / max(angular_speed, 0.001))
        if self.powers(maximum, angular_speed)[1] <= available:
            return maximum
        low, high = 0.0, maximum
        for _ in range(20):
            midpoint = (low + high) / 2
            if self.powers(midpoint, angular_speed)[1] <= available:
                low = midpoint
            else:
                high = midpoint
        return low
