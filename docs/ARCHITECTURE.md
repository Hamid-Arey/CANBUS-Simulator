# Architecture

```mermaid
flowchart LR
  CLI[argparse] --> CFG[YAML defaults and overrides]
  CFG --> ENG[Engine]
  DBC[Strict DBC loader] --> ENG
  ENG --> S[Driver and fault schedules]
  S --> V[Vehicle state]
  V <--> M[Motor, battery, and thermal models]
  V --> T[Telemetry mapper]
  S --> T
  T --> E[cantools encoder]
  E --> R[Transport]
  E --> C[CSV recorder]
```

The vehicle owns a central state in SI units. Each fixed step computes driver intent, safety state, available power, net force and temperature changes. The scenario reads simulation time, speed and distance, and produces driver inputs. Faults can change vehicle constraints or corrupt the output. Post-model sensor faults and message dropout leave the physical state unchanged.

The engine manages independent physics boundaries and per-message deadlines. Scheduler deadlines are calculated as an integer sample index divided by rate. Frames between physics boundaries use the latest physics state and current time-dependent operating flags. Wall deadlines use a monotonic clock anchored to run start. This avoids drift from repeated relative sleeps. A slow host can emit overdue frames in a burst. The scheduler uses one loop and no per-message threads. Tests can iterate frames or step physics without sleeping.

```mermaid
flowchart TD
  A[Parse CLI and merge YAML] --> B[Validate DBC, rates and fault targets]
  B --> C[Open transport and optional recording]
  C --> D[Wait until next event deadline]
  D --> E{Physics boundary due?}
  E -->|Yes| F[Update scenario and faults, then step vehicle]
  E -->|No| G[Process due message batch]
  F --> G
  G --> H[Apply dropout, snapshot and encode]
  H --> I[Transmit and record]
  I --> J{Duration reached or interrupted?}
  J -->|No| D
  J -->|Yes| K[Close resources]
```

Transport implementations receive the same frame object. The Python CAN transports construct standard data frames, UDP adds its own metadata, and the console formats frames. CSV decodes the exact payload that was sent. A send error stops the run and closes resources. The scheduler bounds load estimates with Classical CAN overhead and warns at nominal saturation.
