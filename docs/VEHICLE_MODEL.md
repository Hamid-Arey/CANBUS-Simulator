# Vehicle model

All values in `config/vehicle.yaml` are illustrative dashboard development defaults. The baseline uses a 280 kg car, 0.23 m wheel radius, 4:1 reduction, 120 km/h top speed, 80 kW/200 Nm motor and a nominal 400 V, 7 kWh accumulator. The default physics step is 10 ms. The model omits suspension, tire dynamics, track geometry, detailed cell balancing and real controls or safety validation.

## Mechanics and electrical power

Wheel torque is shaft torque times reduction. Drive force is wheel torque divided by effective wheel radius. Available drive force is limited by traction, acceleration and top speed. Drag is `0.5 × air density × drag area × speed²`. Rolling resistance is `coefficient × mass × gravity`. The car integrates net force over mass to update speed, clamps forward speed at zero and uses trapezoidal integration for distance.

Internal motor angular velocity is speed times reduction divided by wheel radius. Shaft power is torque times angular velocity. Motor and inverter efficiencies and torque-squared copper losses estimate terminal power. Positive current means discharge, negative current means charging. The battery uses `V_terminal = V_open − I × R` and `P_terminal = V_terminal × I`. Open-circuit voltage rises linearly from 87% to 107% of nominal across the SOC range. Stored energy integrates open-circuit electrical power. Reported consumed and recovered energy are terminal energy totals.

The brake pedal requests a total brake force. The model substitutes available regen up to the brake blend, shaft torque limit, minimum regen speed, thermal derating and battery charge acceptance, then uses friction for the remainder. Charge acceptance decreases above 97% SOC and reaches zero at 100%. Discharge current derates at low SOC and reaches zero at the configured cutoff. A shutdown removes drive and regen, with drag, rolling resistance and friction braking continuing.

Lateral acceleration uses a bicycle curvature approximation and a configured cap. Track width converts yaw into left/right speed differences, with mild torque-proportional rear wheel slip. Lap counts come from distance crossing the total track length, with crossing time interpolated within the physics step. Distance and lap count also progress on non-track driver profiles.

## Heat and measurement

Each component has a lumped heat capacity and exchanges heat with coolant. Sources include motor conversion loss and copper loss, inverter conversion loss and battery resistive loss. The radiator exchanges heat with ambient air. Pump and fan thresholds increase heat transfer. A warning threshold drives an indicator, a derate threshold begins a linear torque reduction, and a critical threshold opens the simulated tractive state. Overheat injections add heat in watts each step. The default safety latch preserves thermal shutdown until restart.

Seeded Gaussian noise applies to reported vehicle speed, pack current and temperatures. Current and voltage generate reported electrical power. Cell readings approximate pack voltage divided by series-cell count and use fixed configured spreads. Noise leaves model state unchanged.

## Vehicle configuration

| YAML section | Fields and units |
| --- | --- |
| `vehicle` | `mass_kg`, `maximum_speed_kmh`, `wheel_radius_m`, `gear_reduction_ratio`, `drag_area_m2`, `rolling_resistance_coefficient`, `maximum_acceleration_mps2`, `maximum_braking_mps2`, `maximum_traction_force_n`, `wheelbase_m`, `track_width_m`, `maximum_brake_pressure_bar`, `maximum_lateral_acceleration_mps2`, `wheel_slip_fraction`. Geometry and limits for the force and wheel models. |
| `motor` | `maximum_power_kw`, `maximum_torque_nm`, `efficiency`, `maximum_regen_torque_nm`, `regen_blend`, `minimum_regen_speed_mps`, `copper_loss_w_per_nm_squared`, `inverter_efficiency`. Efficiencies and blend are fractions. |
| `battery` | `nominal_voltage_v`, `capacity_kwh`, `initial_soc_percent`, `maximum_discharge_current_a`, `maximum_charge_current_a`, `internal_resistance_ohm`, `series_cells`, `cell_voltage_spread_v`, `cell_temperature_spread_c`, `auxiliary_power_w`, `low_soc_derating_percent`, `low_soc_cutoff_percent`. Spreads are deviations from the estimated average. |
| `environment` | `ambient_temperature_c` sets starting temperatures and heat sink, `air_density_kg_m3` sets drag density. |
| `simulation` | `timestep_ms`, `random_seed`, `sensor_noise_enabled`, `speed_noise_kmh`, `current_noise_a`, `temperature_noise_c`. Noise magnitudes are standard deviations. |
| `thermal` | Per motor, inverter and battery use `capacity_j_per_c`, `transfer_w_per_c`, `warning_c`, `derate_c`, `critical_c`. Loop settings are `coolant_capacity_j_per_c`, `passive_fraction`, `radiator_w_per_c`, `fan_w_per_c`, `pump_on_c`, `fan_on_c`. |

Extreme custom parameters can saturate DBC encoding ranges. Inspect decoded telemetry after changing model limits. Brake pressure, temperatures and force limits describe scale and behavior for this simulator only.
