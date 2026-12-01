"""Lumped component and coolant heat balances."""

from dataclasses import dataclass, field

COMPONENTS = ("motor", "inverter", "battery")


@dataclass
class Thermal:
    """Integrate heat sources and exchange with coolant and ambient air."""

    specs: dict
    ambient: float
    temperatures: dict[str, float] = field(init=False)
    coolant: float = field(init=False)
    pump: bool = False
    fan: bool = False

    def __post_init__(self) -> None:
        self.temperatures = dict.fromkeys(COMPONENTS, self.ambient)
        self.coolant = self.ambient

    @property
    def warning(self) -> bool:
        """Whether any monitored component reached its warning point."""
        return any(self.temperatures[name] >= self.specs[name]["warning_c"] for name in COMPONENTS)

    @property
    def critical(self) -> bool:
        """Whether any component reached its shutdown threshold."""
        return any(self.temperatures[name] >= self.specs[name]["critical_c"] for name in COMPONENTS)

    @property
    def torque_factor(self) -> float:
        """Use the tightest linear component derating curve."""
        return min(
            max(
                0,
                min(
                    1,
                    (self.specs[n]["critical_c"] - self.temperatures[n])
                    / (self.specs[n]["critical_c"] - self.specs[n]["derate_c"]),
                ),
            )
            for n in COMPONENTS
        )

    def step(
        self,
        losses: dict[str, float],
        dt: float,
        powered: bool,
        pump_failure: bool = False,
        extra_heat: dict[str, float] | None = None,
    ) -> None:
        """Advance temperatures using power in watts and timestep in seconds."""
        spec = self.specs
        self.pump = (
            powered and not pump_failure and (max(self.temperatures.values()) >= spec["pump_on_c"])
        )
        self.fan = powered and self.coolant >= spec["fan_on_c"]
        received = 0.0
        for name in COMPONENTS:
            component = spec[name]
            transfer = component["transfer_w_per_c"] * (
                1 if self.pump else spec["passive_fraction"]
            )
            heat = transfer * (self.temperatures[name] - self.coolant)
            self.temperatures[name] += (
                (losses[name] + (extra_heat or {}).get(name, 0) - heat)
                * dt
                / component["capacity_j_per_c"]
            )
            received += heat
        radiator = spec["radiator_w_per_c"] + self.fan * spec["fan_w_per_c"]
        rejected = radiator * (self.coolant - self.ambient)
        self.coolant += (received - rejected) * dt / spec["coolant_capacity_j_per_c"]
