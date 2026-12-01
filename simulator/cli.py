"""Command-line configuration, logging and simulator lifecycle."""

import argparse
import logging
from pathlib import Path

import can

from .configuration import BACKENDS, LEVELS, load_configuration
from .constants import ROOT
from .engine import Engine
from .faults import FAULT_TYPES, parse_fault
from .scenarios import SCENARIOS
from .scheduler import utilization
from .telemetry import load_database

LOGGER = logging.getLogger(__name__)


def parser() -> argparse.ArgumentParser:
    """Build the simulator command-line parser."""
    p = argparse.ArgumentParser(description="Ravens Racing Electric Formula SAE CAN simulator")
    p.add_argument("--scenario", choices=SCENARIOS, help="Driver scenario (default: normal)")
    p.add_argument("--backend", choices=BACKENDS, help="CAN transport (default: console)")
    p.add_argument("--channel", help="CAN interface or virtual channel name")
    p.add_argument("--bitrate", type=int, help="Nominal bitrate for load estimates and adapters")
    p.add_argument("--host", help="UDP destination hostname or IP")
    p.add_argument("--port", type=int, help="UDP destination port")
    p.add_argument(
        "--duration", type=float, help="Seconds of simulation time (default: continuous)"
    )
    p.add_argument("--seed", type=int, help="Random seed for measurement noise and packet loss")
    p.add_argument("--config", type=Path, help="Simulator YAML overrides")
    p.add_argument("--vehicle-config", type=Path, help="Vehicle YAML overrides")
    p.add_argument("--dbc", type=Path, default=ROOT / "config/racecar.dbc", help="DBC definition")
    p.add_argument("--time-scale", type=float, help="Simulation seconds per wall-clock second")
    p.add_argument("--initial-soc", type=float, help="Starting state of charge in percent")
    p.add_argument("--ambient-temp", type=float, help="Ambient temperature (degC)")
    p.add_argument(
        "--fault", action="append", default=[], help="TYPE[=TARGET]@START[:DURATION][%%SEVERITY]"
    )
    p.add_argument(
        "--drop-message", action="append", default=[], help="ID_OR_GROUP@START[:DURATION]"
    )
    p.add_argument("--no-noise", action="store_true", help="Disable sensor noise")
    p.add_argument("--log-level", type=str.upper, choices=LEVELS, help="Logging threshold")
    p.add_argument("--log-file", type=Path, help="Also append logs to a file")
    p.add_argument("--csv", type=Path, help="Write decoded telemetry CSV (replaces existing file)")
    p.add_argument("--decoded", action="store_true", help="Show decoded signals in console")
    p.add_argument("--quiet", action="store_true", help="Suppress console CAN frames")
    p.add_argument("--list-scenarios", action="store_true", help="List driving scenarios")
    p.add_argument("--list-faults", action="store_true", help="List fault types")
    p.add_argument("--list-messages", action="store_true", help="List DBC CAN messages and rates")
    p.add_argument(
        "--allow-physical-can",
        action="store_true",
        help="Authorize transmission on an isolated physical CAN bench",
    )
    return p


def main(argv: list[str] | None = None) -> int:
    """Run the CLI and return a process exit code."""
    from .can_bus import open_transport

    p = parser()
    args = p.parse_args(argv)
    if args.list_scenarios or args.list_faults:
        if args.list_scenarios:
            for key, description in SCENARIOS.items():
                print(f"{key:22} {description}")
        if args.list_faults:
            print("\n".join(sorted(FAULT_TYPES)))
        if not args.list_messages:
            return 0
    try:
        overrides = {
            key: getattr(args, key)
            for key in (
                "scenario",
                "backend",
                "channel",
                "bitrate",
                "host",
                "port",
                "duration",
                "seed",
                "time_scale",
                "initial_soc",
                "ambient_temp",
                "log_level",
                "no_noise",
            )
            if getattr(args, key) is not None and (key != "no_noise" or args.no_noise)
        }
        config = load_configuration(args.config, args.vehicle_config, overrides)
        db = load_database(args.dbc)
        faults = [parse_fault(item) for item in args.fault]
        faults.extend(parse_fault(item, dropout=True) for item in args.drop_message)
        engine = Engine(config, db, faults)
        rates = config.run["message_rates"]
        nominal = utilization(db, rates, config.run["bitrate"])
        if args.list_messages:
            for message in sorted(db.messages, key=lambda item: item.frame_id):
                print(
                    f"0x{message.frame_id:03X} {message.name:24} "
                    f"{message.length} B {rates.get(message.name, 0):g} Hz"
                )
            print(f"Estimated CAN utilization {nominal:.1%}")
            return 0

        from contextlib import ExitStack

        with ExitStack() as stack:
            if args.log_file and args.csv and args.log_file.resolve() == args.csv.resolve():
                raise ValueError("--log-file and --csv must use different paths")
            protected = [
                args.dbc,
                ROOT / "config/racecar.dbc",
                args.config,
                args.vehicle_config,
                ROOT / "config/simulator.yaml",
                ROOT / "config/vehicle.yaml",
            ]
            for output in (args.log_file, args.csv):
                if output and any(
                    path and path.resolve() == output.resolve() for path in protected
                ):
                    raise ValueError(f"Output path {output} would overwrite an input file")
            root = logging.getLogger()
            old_level = root.level
            root.setLevel(config.run["log_level"])
            stack.callback(root.setLevel, old_level)
            formatter = logging.Formatter("%(asctime)s %(levelname)s %(message)s")
            handlers = [logging.StreamHandler()]
            if args.log_file:
                args.log_file.parent.mkdir(parents=True, exist_ok=True)
                handlers.append(logging.FileHandler(args.log_file, encoding="utf-8"))
            for handler in handlers:
                handler.setFormatter(formatter)
                root.addHandler(handler)
                stack.callback(handler.close)
                stack.callback(root.removeHandler, handler)
            LOGGER.info(
                "Starting %s over %s, %.3fs timestep, %g× pace, %d bit/s, seed %d, DBC %s",
                engine.scenario,
                config.run["backend"],
                engine.dt,
                config.run["time_scale"],
                config.run["bitrate"],
                config.car["simulation"]["random_seed"],
                args.dbc,
            )
            load = nominal * config.run["time_scale"]
            if load >= 1:
                LOGGER.warning(
                    "Scheduled CAN load %.1f%% exceeds or matches nominal capacity", load * 100
                )
            try:
                transport = stack.enter_context(
                    open_transport(
                        config.run,
                        allow_physical=args.allow_physical_can,
                        quiet=args.quiet,
                        decoded=args.decoded,
                    )
                )
                engine.run(transport, args.csv, args.decoded)
            except KeyboardInterrupt:
                LOGGER.info("Interrupted by user")
            except (OSError, ValueError, can.CanError, ImportError, NotImplementedError) as exc:
                LOGGER.error("Simulation stopped: %s", exc)
                return 1
            finally:
                LOGGER.info("Simulator shutdown")
    except KeyboardInterrupt:
        return 0
    except (ValueError, OSError) as exc:
        p.error(str(exc))
    return 0
