# Temporary CAN protocol

This development protocol uses standard 11-bit Classical CAN data frames.
The nominal bitrate is configurable and defaults to 500,000 bit/s.
All bit offsets are zero-based and every signal is little-endian.
Physical value = raw × scale + offset. Examples use representative wire values.
Frames named BatteryEnergy and LapHistory carry quantities split out to fit eight bytes.

Default worst-case estimated load is **6.84%** at 500,000 bit/s
with 296 frames/s. The estimate sums each message rate times
`47 + 8 × DLC + floor((33 + 8 × DLC) / 4)` bits per standard frame
including intermission and a stuffing allowance. Multiply by time scale for
wall-clock load. Other bus traffic, retries and arbitration are outside this estimate.

StateOfCharge has a normal range of 0–100%. Raw `0xFFFF` decodes to 655.35%
and is the invalid-sensor sentinel. The other sensor faults set SensorInvalid
in SafetyStatus and BMSStatus. Other generic invalid readings use the upper
transmittable value for their signal. Use validity and freshness in addition to values.

Flags use 0 = False and 1 = True. For programmatic branching use numeric decoding.
A lap time of zero for PreviousLapTime or BestLapTime means no completed lap yet.

## VehicleDynamics · 0x100 (256)

Payload length **7 bytes**. Default rate **50 Hz**.

| Signal | Start | Bits | Order | Signed | Scale | Offset | Unit | Min | Max | Values |
| --- | ---: | ---: | --- | --- | ---: | ---: | --- | ---: | ---: | --- |
| VehicleSpeed | 0 | 16 | LE | no | 0.01 | 0 | km/h | 0 | 655.35 | — |
| LongitudinalAcceleration | 16 | 16 | LE | yes | 0.01 | 0 | m/s2 | -327.68 | 327.67 | — |
| LateralAcceleration | 32 | 16 | LE | yes | 0.01 | 0 | m/s2 | -327.68 | 327.67 | — |
| Stationary | 48 | 1 | LE | no | 1 | 0 | — | 0 | 1 | 0=False, 1=True |

Example `68 10 83 FF FA 00 00` decodes to VehicleSpeed=42, LongitudinalAcceleration=-1.25, LateralAcceleration=2.5, Stationary=False.

## DriverInputs · 0x101 (257)

Payload length **8 bytes**. Default rate **50 Hz**.

| Signal | Start | Bits | Order | Signed | Scale | Offset | Unit | Min | Max | Values |
| --- | ---: | ---: | --- | --- | ---: | ---: | --- | ---: | ---: | --- |
| Accelerator | 0 | 8 | LE | no | 0.5 | 0 | % | 0 | 100 | — |
| Brake | 8 | 8 | LE | no | 0.5 | 0 | % | 0 | 100 | — |
| BrakePressure | 16 | 16 | LE | no | 0.1 | 0 | bar | 0 | 6553.5 | — |
| SteeringAngle | 32 | 8 | LE | yes | 0.5 | 0 | deg | -64 | 63.5 | — |
| RequestedTorque | 40 | 16 | LE | yes | 0.1 | 0 | Nm | -3276.8 | 3276.7 | — |
| RegenRequest | 56 | 8 | LE | no | 0.5 | 0 | % | 0 | 100 | — |

Example `00 00 00 00 00 00 00 00` decodes to Accelerator=0, Brake=0, BrakePressure=0, SteeringAngle=0, RequestedTorque=0, RegenRequest=0.

## VehicleStatus · 0x102 (258)

Payload length **2 bytes**. Default rate **20 Hz**.

| Signal | Start | Bits | Order | Signed | Scale | Offset | Unit | Min | Max | Values |
| --- | ---: | ---: | --- | --- | ---: | ---: | --- | ---: | ---: | --- |
| Powered | 0 | 1 | LE | no | 1 | 0 | — | 0 | 1 | 0=False, 1=True |
| TractiveActive | 1 | 1 | LE | no | 1 | 0 | — | 0 | 1 | 0=False, 1=True |
| ReadyToDrive | 2 | 1 | LE | no | 1 | 0 | — | 0 | 1 | 0=False, 1=True |
| VehicleFault | 3 | 1 | LE | no | 1 | 0 | — | 0 | 1 | 0=False, 1=True |
| TorqueDerating | 4 | 1 | LE | no | 1 | 0 | — | 0 | 1 | 0=False, 1=True |
| ThermalWarning | 5 | 1 | LE | no | 1 | 0 | — | 0 | 1 | 0=False, 1=True |
| DriveMode | 6 | 3 | LE | no | 1 | 0 | — | 0 | 3 | 0=Off, 1=Normal, 2=Race, 3=Launch |

Example `80 00` decodes to Powered=False, TractiveActive=False, ReadyToDrive=False, VehicleFault=False, TorqueDerating=False, ThermalWarning=False, DriveMode=Race.

## MotorTelemetry · 0x110 (272)

Payload length **7 bytes**. Default rate **20 Hz**.

| Signal | Start | Bits | Order | Signed | Scale | Offset | Unit | Min | Max | Values |
| --- | ---: | ---: | --- | --- | ---: | ---: | --- | ---: | ---: | --- |
| MotorTorque | 0 | 16 | LE | yes | 0.1 | 0 | Nm | -3276.8 | 3276.7 | — |
| MotorPower | 16 | 16 | LE | yes | 0.01 | 0 | kW | -327.68 | 327.67 | — |
| MotorTemperature | 32 | 16 | LE | yes | 0.1 | 0 | degC | -3276.8 | 3276.7 | — |
| MotorEnabled | 48 | 1 | LE | no | 1 | 0 | — | 0 | 1 | 0=False, 1=True |
| MotorFault | 49 | 1 | LE | no | 1 | 0 | — | 0 | 1 | 0=False, 1=True |
| TorqueLimited | 50 | 1 | LE | no | 1 | 0 | — | 0 | 1 | 0=False, 1=True |

Example `00 00 00 00 00 00 00` decodes to MotorTorque=0, MotorPower=0, MotorTemperature=0, MotorEnabled=False, MotorFault=False, TorqueLimited=False.

## InverterTelemetry · 0x111 (273)

Payload length **7 bytes**. Default rate **10 Hz**.

| Signal | Start | Bits | Order | Signed | Scale | Offset | Unit | Min | Max | Values |
| --- | ---: | ---: | --- | --- | ---: | ---: | --- | ---: | ---: | --- |
| InverterTemperature | 0 | 16 | LE | yes | 0.1 | 0 | degC | -3276.8 | 3276.7 | — |
| DCBusVoltage | 16 | 16 | LE | no | 0.1 | 0 | V | 0 | 6553.5 | — |
| DCCurrent | 32 | 16 | LE | yes | 0.1 | 0 | A | -3276.8 | 3276.7 | — |
| InverterEnabled | 48 | 1 | LE | no | 1 | 0 | — | 0 | 1 | 0=False, 1=True |
| InverterFault | 49 | 1 | LE | no | 1 | 0 | — | 0 | 1 | 0=False, 1=True |
| PowerLimited | 50 | 1 | LE | no | 1 | 0 | — | 0 | 1 | 0=False, 1=True |

Example `00 00 00 00 00 00 00` decodes to InverterTemperature=0, DCBusVoltage=0, DCCurrent=0, InverterEnabled=False, InverterFault=False, PowerLimited=False.

## BatteryTelemetry · 0x120 (288)

Payload length **8 bytes**. Default rate **10 Hz**.

| Signal | Start | Bits | Order | Signed | Scale | Offset | Unit | Min | Max | Values |
| --- | ---: | ---: | --- | --- | ---: | ---: | --- | ---: | ---: | --- |
| StateOfCharge | 0 | 16 | LE | no | 0.01 | 0 | % | 0 | 655.35 | — |
| PackVoltage | 16 | 16 | LE | no | 0.1 | 0 | V | 0 | 6553.5 | — |
| PackCurrent | 32 | 16 | LE | yes | 0.1 | 0 | A | -3276.8 | 3276.7 | — |
| ElectricalPower | 48 | 16 | LE | yes | 0.01 | 0 | kW | -327.68 | 327.67 | — |

Example `1C 25 D2 0F 1A FF 5C FC` decodes to StateOfCharge=95, PackVoltage=405, PackCurrent=-23, ElectricalPower=-9.32.

## BatteryCellTelemetry · 0x121 (289)

Payload length **8 bytes**. Default rate **5 Hz**.

| Signal | Start | Bits | Order | Signed | Scale | Offset | Unit | Min | Max | Values |
| --- | ---: | ---: | --- | --- | ---: | ---: | --- | ---: | ---: | --- |
| MinCellVoltage | 0 | 12 | LE | no | 0.002 | 0 | V | 0 | 8.19 | — |
| MaxCellVoltage | 12 | 12 | LE | no | 0.002 | 0 | V | 0 | 8.19 | — |
| AvgCellVoltage | 24 | 12 | LE | no | 0.002 | 0 | V | 0 | 8.19 | — |
| MinCellTemperature | 36 | 9 | LE | yes | 0.5 | 0 | degC | -128 | 127.5 | — |
| MaxCellTemperature | 45 | 9 | LE | yes | 0.5 | 0 | degC | -128 | 127.5 | — |
| AvgCellTemperature | 54 | 9 | LE | yes | 0.5 | 0 | degC | -128 | 127.5 | — |

Example `00 00 00 00 00 00 00 00` decodes to MinCellVoltage=0, MaxCellVoltage=0, AvgCellVoltage=0, MinCellTemperature=0, MaxCellTemperature=0, AvgCellTemperature=0.

## BMSStatus · 0x122 (290)

Payload length **1 bytes**. Default rate **10 Hz**.

| Signal | Start | Bits | Order | Signed | Scale | Offset | Unit | Min | Max | Values |
| --- | ---: | ---: | --- | --- | ---: | ---: | --- | ---: | ---: | --- |
| BMSFault | 0 | 1 | LE | no | 1 | 0 | — | 0 | 1 | 0=False, 1=True |
| LowCharge | 1 | 1 | LE | no | 1 | 0 | — | 0 | 1 | 0=False, 1=True |
| ChargeLimited | 2 | 1 | LE | no | 1 | 0 | — | 0 | 1 | 0=False, 1=True |
| BatteryThermalWarning | 3 | 1 | LE | no | 1 | 0 | — | 0 | 1 | 0=False, 1=True |
| SensorInvalid | 4 | 1 | LE | no | 1 | 0 | — | 0 | 1 | 0=False, 1=True |

Example `00` decodes to BMSFault=False, LowCharge=False, ChargeLimited=False, BatteryThermalWarning=False, SensorInvalid=False.

## BatteryEnergy · 0x123 (291)

Payload length **8 bytes**. Default rate **5 Hz**.

| Signal | Start | Bits | Order | Signed | Scale | Offset | Unit | Min | Max | Values |
| --- | ---: | ---: | --- | --- | ---: | ---: | --- | ---: | ---: | --- |
| EnergyRemaining | 0 | 16 | LE | no | 0.001 | 0 | kWh | 0 | 65.535 | — |
| EnergyConsumed | 16 | 24 | LE | no | 0.001 | 0 | kWh | 0 | 16777.215 | — |
| EnergyRecovered | 40 | 24 | LE | no | 0.001 | 0 | kWh | 0 | 16777.215 | — |

Example `00 00 00 00 00 00 00 00` decodes to EnergyRemaining=0, EnergyConsumed=0, EnergyRecovered=0.

## WheelSpeeds · 0x130 (304)

Payload length **8 bytes**. Default rate **50 Hz**.

| Signal | Start | Bits | Order | Signed | Scale | Offset | Unit | Min | Max | Values |
| --- | ---: | ---: | --- | --- | ---: | ---: | --- | ---: | ---: | --- |
| FrontLeftSpeed | 0 | 16 | LE | no | 0.01 | 0 | km/h | 0 | 655.35 | — |
| FrontRightSpeed | 16 | 16 | LE | no | 0.01 | 0 | km/h | 0 | 655.35 | — |
| RearLeftSpeed | 32 | 16 | LE | no | 0.01 | 0 | km/h | 0 | 655.35 | — |
| RearRightSpeed | 48 | 16 | LE | no | 0.01 | 0 | km/h | 0 | 655.35 | — |

Example `00 00 00 00 00 00 00 00` decodes to FrontLeftSpeed=0, FrontRightSpeed=0, RearLeftSpeed=0, RearRightSpeed=0.

## CoolingTelemetry · 0x140 (320)

Payload length **3 bytes**. Default rate **5 Hz**.

| Signal | Start | Bits | Order | Signed | Scale | Offset | Unit | Min | Max | Values |
| --- | ---: | ---: | --- | --- | ---: | ---: | --- | ---: | ---: | --- |
| CoolantTemperature | 0 | 16 | LE | yes | 0.1 | 0 | degC | -3276.8 | 3276.7 | — |
| PumpOn | 16 | 1 | LE | no | 1 | 0 | — | 0 | 1 | 0=False, 1=True |
| FanOn | 17 | 1 | LE | no | 1 | 0 | — | 0 | 1 | 0=False, 1=True |
| CoolingFault | 18 | 1 | LE | no | 1 | 0 | — | 0 | 1 | 0=False, 1=True |

Example `00 00 00` decodes to CoolantTemperature=0, PumpOn=False, FanOn=False, CoolingFault=False.

## SafetyStatus · 0x150 (336)

Payload length **1 bytes**. Default rate **20 Hz**.

| Signal | Start | Bits | Order | Signed | Scale | Offset | Unit | Min | Max | Values |
| --- | ---: | ---: | --- | --- | ---: | ---: | --- | ---: | ---: | --- |
| BMSFault | 0 | 1 | LE | no | 1 | 0 | — | 0 | 1 | 0=False, 1=True |
| IMDFault | 1 | 1 | LE | no | 1 | 0 | — | 0 | 1 | 0=False, 1=True |
| BrakePlausibilityFault | 2 | 1 | LE | no | 1 | 0 | — | 0 | 1 | 0=False, 1=True |
| AcceleratorPlausibilityFault | 3 | 1 | LE | no | 1 | 0 | — | 0 | 1 | 0=False, 1=True |
| ShutdownCircuitClosed | 4 | 1 | LE | no | 1 | 0 | — | 0 | 1 | 0=False, 1=True |
| EmergencyShutdown | 5 | 1 | LE | no | 1 | 0 | — | 0 | 1 | 0=False, 1=True |
| CriticalFault | 6 | 1 | LE | no | 1 | 0 | — | 0 | 1 | 0=False, 1=True |
| SensorInvalid | 7 | 1 | LE | no | 1 | 0 | — | 0 | 1 | 0=False, 1=True |

Example `10` decodes to BMSFault=False, IMDFault=False, BrakePlausibilityFault=False, AcceleratorPlausibilityFault=False, ShutdownCircuitClosed=True, EmergencyShutdown=False, CriticalFault=False, SensorInvalid=False.

## RaceTelemetry · 0x160 (352)

Payload length **8 bytes**. Default rate **10 Hz**.

| Signal | Start | Bits | Order | Signed | Scale | Offset | Unit | Min | Max | Values |
| --- | ---: | ---: | --- | --- | ---: | ---: | --- | ---: | ---: | --- |
| LapNumber | 0 | 16 | LE | no | 1 | 0 | — | 0 | 65535 | — |
| SessionTime | 16 | 24 | LE | no | 0.1 | 0 | s | 0 | 1677721.5 | — |
| Distance | 40 | 24 | LE | no | 0.1 | 0 | m | 0 | 1677721.5 | — |

Example `01 00 00 00 00 00 00 00` decodes to LapNumber=1, SessionTime=0, Distance=0.

## LapHistory · 0x161 (353)

Payload length **8 bytes**. Default rate **10 Hz**.

| Signal | Start | Bits | Order | Signed | Scale | Offset | Unit | Min | Max | Values |
| --- | ---: | ---: | --- | --- | ---: | ---: | --- | ---: | ---: | --- |
| LapTime | 0 | 24 | LE | no | 0.01 | 0 | s | 0 | 167772.15 | — |
| PreviousLapTime | 24 | 20 | LE | no | 0.01 | 0 | s | 0 | 10485.75 | — |
| BestLapTime | 44 | 20 | LE | no | 0.01 | 0 | s | 0 | 10485.75 | — |

Example `00 00 00 00 00 00 00 00` decodes to LapTime=0, PreviousLapTime=0, BestLapTime=0.

## LaunchControlStatus · 0x170 (368)

Payload length **1 bytes**. Default rate **20 Hz**.

| Signal | Start | Bits | Order | Signed | Scale | Offset | Unit | Min | Max | Values |
| --- | ---: | ---: | --- | --- | ---: | ---: | --- | ---: | ---: | --- |
| LaunchState | 0 | 3 | LE | no | 1 | 0 | — | 0 | 5 | 0=Disabled, 1=Standby, 2=Armed, 3=Active, 4=Completed, 5=Fault |

Example `02` decodes to LaunchState=Armed.

## SimulatorHeartbeat · 0x180 (384)

Payload length **5 bytes**. Default rate **1 Hz**.

| Signal | Start | Bits | Order | Signed | Scale | Offset | Unit | Min | Max | Values |
| --- | ---: | ---: | --- | --- | ---: | ---: | --- | ---: | ---: | --- |
| ProtocolVersion | 0 | 8 | LE | no | 1 | 0 | — | 0 | 255 | — |
| Tick | 8 | 32 | LE | no | 1 | 0 | — | 0 | 4294967295 | — |

Example `01 00 00 00 00` decodes to ProtocolVersion=1, Tick=0.
