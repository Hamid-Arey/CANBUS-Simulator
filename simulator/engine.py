"""Run fixed-step simulation and independent message deadlines."""

import csv
import logging
from collections.abc import Iterator
from pathlib import Path
from random import Random
from time import monotonic, sleep
from typing import TextIO

import cantools

from .can_bus import Frame, Transport
from .configuration import Configuration
from .faults import MESSAGE_FAULTS, SIGNAL_FAULTS, Fault, FaultManager, scenario_faults
from .scenarios import SCENARIOS, driver_inputs
from .scheduler import deadlines
from .telemetry import DIAGNOSTICS, Telemetry, encode
from .vehicle import Vehicle

LOGGER = logging.getLogger(__name__)


class Recording:
    """Stream long-format decoded CSV including the DBC unit per signal."""

    def __init__(self, file: TextIO, db: cantools.database.Database) -> None:
        self.writer = csv.writer(file)
        self.writer.writerow(("simulation_time_s", "can_id", "message", "signal", "unit", "value"))
        self.db = db

    def write(self, frame: Frame) -> None:
        """Record one row per transmitted signal, using the same bytes receivers see."""
        message = self.db.get_message_by_frame_id(frame.identifier)
        values = message.decode(frame.payload, decode_choices=False)
        for signal in message.signals:
            self.writer.writerow(
                (
                    f"{frame.timestamp:.9f}",
                    f"0x{frame.identifier:03X}",
                    message.name,
                    signal.name,
                    signal.unit or "",
                    values[signal.name],
                )
            )


class Engine:
    """Own deterministic simulation state, fault schedules and CAN encoding."""

    def __init__(
        self,
        settings: Configuration,
        db: cantools.database.Database,
        faults: list[Fault] | None = None,
    ) -> None:
        self.settings = settings.run
        self.db = db
        self.scenario = self.settings["scenario"]
        if not isinstance(self.scenario, str) or self.scenario not in SCENARIOS:
            raise ValueError(f"Unknown scenario {self.scenario!r}; use --list-scenarios")
        self.vehicle = Vehicle(settings.car, sum(segment[0] for segment in self.settings["track"]))
        self.dt = settings.car["simulation"]["timestep_ms"] / 1000
        seed = settings.car["simulation"]["random_seed"]
        self.telemetry = Telemetry(self.vehicle, Random(seed))
        self.faults = FaultManager(
            scenario_faults(self.scenario) + (faults or []),
            self.settings["latch_safety_faults"],
            Random(seed + 1),
        )
        self.messages = {message.name: message for message in db.messages}
        self.tick = 0
        self.sequence = 0
        self.last_status = None
        self.schedule = deadlines(self.settings["message_rates"])
        self.next_event = next(self.schedule, (float("inf"), []))
        available = self.telemetry.snapshot(0, 0, self.faults)
        for name, rate in self.settings["message_rates"].items():
            if name not in self.messages:
                raise ValueError(f"Configured message {name} missing from DBC")
            if rate and (
                name not in available
                or any(s.name not in available[name] for s in self.messages[name].signals)
            ):
                raise ValueError(f"No telemetry mapping for all signals in DBC message {name}")
        for fault in self.faults.faults:
            target = fault.target
            if fault.kind in MESSAGE_FAULTS:
                rates = self.settings["message_rates"]
                if target == "all":
                    names = set(rates)
                elif target in self.settings["groups"]:
                    names = set(self.settings["groups"][target])
                elif target in rates:
                    names = {target}
                else:
                    try:
                        identifier = int(target, 16 if target.lower().startswith("0x") else 10)
                        names = {db.get_message_by_frame_id(identifier).name}
                    except (KeyError, ValueError) as exc:
                        raise ValueError(f"Unknown CAN fault target {target!r}") from exc
                    if not names <= rates.keys():
                        raise ValueError(f"CAN fault target {target!r} is not scheduled")
                self.faults.targets[fault] = names
            elif fault.kind in SIGNAL_FAULTS:
                message, _, signal = target.partition(".")
                if message not in self.messages or not any(
                    s.name == signal for s in self.messages[message].signals
                ):
                    raise ValueError(f"Unknown sensor {target!r}; use Message.Signal")

    def _refresh(self, timestamp: float) -> None:
        self.faults.update(timestamp)
        state = self.vehicle.state
        inputs = driver_inputs(self.scenario, timestamp, state.speed, state.distance, self.settings)
        self.vehicle.set_inputs(inputs, self.faults)
        status = (inputs.powered, state.tractive, state.ready, state.critical, state.launch)
        if status != self.last_status:
            LOGGER.info(
                "State at %.3fs powered=%s tractive=%s ready=%s critical=%s launch=%s",
                timestamp,
                *status[:-1],
                status[-1].name,
            )
            self.last_status = status

    def step(self) -> None:
        """Advance the physics by one fixed interval with no wall-clock wait."""
        t = self.tick * self.dt
        self.tick += 1
        boundary = self.tick * self.dt
        self._refresh(boundary)
        self.vehicle.step(self.vehicle.state.inputs, self.faults, t, self.dt)
        self._refresh(boundary)

    def frames_until(
        self, duration: float | None, *, realtime: bool = False, decoded: bool = False
    ) -> Iterator[Frame]:
        """Yield frames through duration inclusive, optionally pacing against monotonic time."""
        start = self.tick * self.dt
        while self.next_event[0] < start - 1e-9:
            self.next_event = next(self.schedule, (float("inf"), []))
        origin = monotonic() - start / self.settings["time_scale"]
        while True:
            event = self.next_event
            physics = (self.tick + 1) * self.dt
            timestamp = min(physics, event[0])
            if duration is not None and timestamp > duration + 1e-9:
                break
            if realtime:
                delay = origin + timestamp / self.settings["time_scale"] - monotonic()
                if delay > 0:
                    sleep(delay)
            if physics <= timestamp + 1e-9:
                self.step()
            if event[0] > timestamp + 1e-9:
                continue
            timestamp, names = event
            self.next_event = next(self.schedule, (float("inf"), []))
            self._refresh(timestamp)
            values = self.telemetry.snapshot(timestamp, self.tick, self.faults)
            for name in names:
                if self.faults.drops(name) or (
                    self.vehicle.state.critical
                    and not self.settings["diagnostics_during_shutdown"]
                    and name not in DIAGNOSTICS
                ):
                    continue
                message = self.messages[name]
                payload = encode(message, values[name], self.faults)
                labels = (
                    {
                        key: value if isinstance(value, (int, float)) else str(value)
                        for key, value in message.decode(payload).items()
                    }
                    if decoded
                    else None
                )
                yield Frame(message.frame_id, payload, self.sequence, timestamp, name, labels)
                self.sequence = (self.sequence + 1) % (2**32)

    def run(self, transport: Transport, csv_path: Path | None, decoded: bool) -> None:
        """Transmit and optionally record paced frames, closing CSV on interruption."""
        from contextlib import nullcontext

        if csv_path is not None:
            csv_path.parent.mkdir(parents=True, exist_ok=True)
        with (
            csv_path.open("w", encoding="utf-8", newline="") if csv_path else nullcontext()
        ) as file:
            recording = Recording(file, self.db) if file is not None else None
            for frame in self.frames_until(
                self.settings["duration"], realtime=True, decoded=decoded
            ):
                transport.send(frame)
                if recording:
                    recording.write(frame)
