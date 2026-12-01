# Fault injection

Repeat `--fault` to schedule multiple independent events. Syntax is
`TYPE[=TARGET]@START[:DURATION][%SEVERITY]`, in simulation seconds. Use nonnegative decimal start times and strictly positive durations. An omitted duration means the fault continues until restart. An event affects times at or after start and before end. Physical effects are applied on physics step boundaries. Frame suppression and corruption are evaluated at message deadlines.

| Fault | Effect and optional severity |
| --- | --- |
| `bms`, `imd` | Corresponding safety flag, open shutdown circuit, tractive and ready off |
| `emergency-shutdown` | Emergency and critical flags, no drive torque, coasting/friction braking |
| `accelerator`, `brake` | Pedal plausibility flag and critical shutdown |
| `motor`, `inverter` | Component fault flag and critical shutdown |
| `cooling-pump` | Pump off, cooling fault flag and lower heat transfer |
| `battery-overheat`, `motor-overheat`, `inverter-overheat` | Extra component heat, default 30,000 W. Severity is watts. |
| `low-soc` | Cap actual charge at severity in percent, default 5%. Clearing stops the cap. |
| `missing=TARGET` | Suppress selected scheduled CAN messages |
| `packet-loss=TARGET` | Seeded per-frame loss probability in 0–1, default 0.25 |
| `stuck=Message.Signal` | Repeat the first transmitted reading during the fault |
| `invalid=Message.Signal` | Transmit the documented sentinel or the highest encodable value |
| `spike=Message.Signal` | Add severity in physical units, default +100, then bound for encoding |

By default BMS, IMD, emergency, plausibility, motor and inverter faults latch until restart. Thermal critical shutdown also latches after crossing a critical temperature. With `latch_safety_faults: false` in simulator YAML, timed faults clear at their end and thermal shutdown clears below the critical threshold. There is no simulated reset command during a run. A normally temporary temperature fault can still trigger a latched critical shutdown.

Missing frames can be selected by ID in hexadecimal or decimal, DBC message name, group name or `all`. Bundled groups include `battery`, `drivetrain`, `race` and `safety`. Use `--drop-message TARGET@START[:DURATION]` as a shorthand for missing messages. Other messages retain their own schedule. Diagnostic and heartbeat frames continue after shutdown by default along with normal telemetry. With `diagnostics_during_shutdown: false`, only VehicleStatus, SafetyStatus, BMSStatus and SimulatorHeartbeat continue, subject to explicit drop faults.

```sh
python main.py --scenario endurance --fault bms@30 --fault imd@60
python main.py --scenario normal --drop-message 0x120@10:5
python main.py --scenario normal --fault "packet-loss=battery@3:5%0.4"
python main.py --scenario autocross --drop-message all@8:3
python main.py --scenario normal --fault invalid=BatteryTelemetry.StateOfCharge@3:4
```

Watch fault and clearance events on stderr. Test warning latching with BMS or IMD, stale indicators with a targeted or complete dropout, and invalid formatting with the SOC sentinel. Treat a stale safety frame as unavailable, and keep it distinct from a recently received clear state.
