# Driving scenarios

Choose a scenario with `--scenario NAME`. Simulation starts at rest. All profiles use the same vehicle model. Example durations are simulation seconds, and startup and track settings can be overridden in YAML.

| Scenario and example | Expected vehicle and dashboard behavior |
| --- | --- |
| `python main.py --scenario idle --duration 5` | Stationary, powered auxiliaries, low positive pack current, stable temperature and live messages. |
| `python main.py --scenario startup --duration 8` | Off at start, powered at 1 s, tractive at 3 s and ready at 5 s by default. Observe each indicator independently. |
| `python main.py --scenario normal --duration 35` | Partial throttle, gentle steering, cruising, moderate braking and periodic stops. Observe linked speed, power and pack energy. |
| `python main.py --scenario acceleration --duration 30` | Throttle reaches 100%, torque becomes constrained by traction and power, and speed levels at the configured cap. |
| `python main.py --scenario regenerative-braking --duration 20` | Propulsion through 7 s, then braking with negative pack current and increasing recovered energy. Friction takes over near zero speed or at charge limits. |
| `python main.py --scenario launch-control --duration 15` | Standby, armed at 2 s, active at 4 s, completed at 9 s and standby at 13 s. The dashboard sees Disabled in other scenarios, or Fault during launch shutdown. |
| `python main.py --scenario autocross --duration 60` | Track segments alternate acceleration, braking and steering. Lateral acceleration and individual wheel speeds vary together. Lap time resets at distance crossings. |
| `python main.py --scenario endurance --duration 1200 --time-scale 5 --quiet` | Repeats the configured track at reduced pace. Accumulated energy and heat rise with use, cooling activates as needed and available power can fall. |
| `python main.py --scenario overheating --duration 18` | High throttle plus exaggerated injected motor heat so the complete warning sequence fits a short demo. Watch thermal warning, progressive torque reduction and critical shutdown while speed decays. |
| `python main.py --scenario bms-fault --duration 12` | At 5 s, BMS flag asserts and tractive and ready flags clear. Diagnostics continue. |
| `python main.py --scenario imd-fault --duration 12` | At 5 s, IMD flag asserts and tractive and ready flags clear. Diagnostics continue. |
| `python main.py --scenario missing-messages --duration 12` | Battery-group frames disappear at 5 s and return at 10 s. Other dashboard data remains live. |
| `python main.py --scenario invalid-sensors --duration 15` | Vehicle speed is stuck from 3–6 s, spikes from 7–7.5 s, and SOC reports the invalid sentinel from 9–13 s. Validity flags let the dashboard distinguish corrupt values. |
| `python main.py --scenario emergency-shutdown --duration 12` | At 5 s, the shutdown circuit opens, torque goes to zero and the moving car coasts or brakes while diagnostics continue. |

`track` is a list of segments `[length_m, target_speed_kmh, road_wheel_angle_deg]`. Track progress wraps at the sum of the lengths. `startup_times_s` gives the ordered low-voltage, tractive and ready boundaries. These transitions model dashboard states for development.
