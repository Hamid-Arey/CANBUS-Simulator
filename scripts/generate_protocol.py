"""Generate or check the temporary CAN protocol tables from the DBC."""

import argparse

from simulator.configuration import load_configuration
from simulator.constants import ROOT
from simulator.scheduler import utilization
from simulator.telemetry import load_database


def render() -> str:
    """Generate CAN frame layouts and representative decoded payloads."""
    settings = load_configuration().run
    rates = settings["message_rates"]
    db = load_database(ROOT / "config/racecar.dbc")
    load = utilization(db, rates, settings["bitrate"])
    lines = [
        "# Temporary CAN protocol",
        "",
        "This development protocol uses standard 11-bit Classical CAN data frames.",
        "The nominal bitrate is configurable and defaults to 500,000 bit/s.",
        "All bit offsets are zero-based and every signal is little-endian.",
        "Physical value = raw × scale + offset. Examples use representative wire values.",
        "Frames named BatteryEnergy and LapHistory carry quantities split out to fit eight bytes.",
        "",
        f"Default worst-case estimated load is **{load:.2%}** at {settings['bitrate']:,} bit/s",
        f"with {sum(rates.values()):g} frames/s. The estimate sums each message rate times",
        "`47 + 8 × DLC + floor((33 + 8 × DLC) / 4)` bits per standard frame",
        "including intermission and a stuffing allowance. Multiply by time scale for",
        "wall-clock load. Other bus traffic, retries and arbitration are outside this estimate.",
        "",
        "StateOfCharge has a normal range of 0–100%. Raw `0xFFFF` decodes to 655.35%",
        "and is the invalid-sensor sentinel. The other sensor faults set SensorInvalid",
        "in SafetyStatus and BMSStatus. Other generic invalid readings use the upper",
        "transmittable value for their signal. Use validity and freshness in addition to values.",
        "",
        "Flags use 0 = False and 1 = True. For programmatic branching use numeric decoding.",
        "A lap time of zero for PreviousLapTime or BestLapTime means no completed lap yet.",
        "",
    ]
    examples = {
        "VehicleSpeed": 42,
        "LongitudinalAcceleration": -1.25,
        "LateralAcceleration": 2.5,
        "StateOfCharge": 95,
        "PackVoltage": 405,
        "PackCurrent": -23,
        "ElectricalPower": -9.32,
        "LaunchState": 2,
        "DriveMode": 2,
        "ProtocolVersion": 1,
        "LapNumber": 1,
        "ShutdownCircuitClosed": 1,
    }
    for message in sorted(db.messages, key=lambda item: item.frame_id):
        lines.extend(
            [
                f"## {message.name} · 0x{message.frame_id:03X} ({message.frame_id})",
                "",
                f"Payload length **{message.length} bytes**. Default rate **{rates.get(message.name, 0):g} Hz**.",
                "",
                "| Signal | Start | Bits | Order | Signed | Scale | Offset | Unit | Min | Max | Values |",
                "| --- | ---: | ---: | --- | --- | ---: | ---: | --- | ---: | ---: | --- |",
            ]
        )
        values = {}
        for signal in message.signals:
            choices = (
                ", ".join(
                    f"{code}={label}" for code, label in sorted((signal.choices or {}).items())
                )
                or "—"
            )
            lines.append(
                f"| {signal.name} | {signal.start} | {signal.length} | LE | "
                f"{'yes' if signal.is_signed else 'no'} | {signal.scale:g} | {signal.offset:g} | "
                f"{signal.unit or '—'} | {signal.minimum:.12g} | {signal.maximum:.12g} | {choices} |"
            )
            values[signal.name] = examples.get(signal.name, max(0, signal.minimum))
        payload = message.encode(values)
        decoded = message.decode(payload, decode_choices=True)
        example = ", ".join(
            f"{key}={value:g}" if isinstance(value, (int, float)) else f"{key}={value}"
            for key, value in ((signal.name, decoded[signal.name]) for signal in message.signals)
        )
        lines.extend(["", f"Example `{payload.hex(' ').upper()}` decodes to {example}.", ""])
    return "\n".join(lines)


def main() -> None:
    """Write protocol documentation or exit unsuccessfully if it has drifted."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    path = ROOT / "docs/CAN_PROTOCOL.md"
    expected = render()
    if args.check:
        if path.read_text(encoding="utf-8") != expected:
            parser.error("Protocol document differs. Run python -m scripts.generate_protocol")
    else:
        path.write_text(expected, encoding="utf-8")


if __name__ == "__main__":
    main()
