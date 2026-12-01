import socket
import subprocess
import sys

import pytest

from simulator.can_bus import Frame
from simulator.cli import main
from simulator.constants import ROOT


def test_help_lists_fault_syntax(capsys):
    with pytest.raises(SystemExit) as exc:
        main(["--help"])
    assert exc.value.code == 0
    assert "%SEVERITY" in capsys.readouterr().out


def test_console_cli_and_capture(tmp_path, capsys):
    capture = tmp_path / "recordings" / "frames.csv"
    assert main(["--scenario", "idle", "--duration", "0", "--decoded", "--csv", str(capture)]) == 0
    output = capsys.readouterr().out
    assert "VehicleDynamics" in output and "VehicleSpeed" in output
    assert "simulation_time_s" in capture.read_text(encoding="utf-8")


def test_udp_between_processes(db):
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as receiver:
        receiver.bind(("127.0.0.1", 0))
        receiver.settimeout(3)
        port = receiver.getsockname()[1]
        result = subprocess.run(
            [
                sys.executable,
                "main.py",
                "--backend",
                "udp",
                "--host",
                "127.0.0.1",
                "--port",
                str(port),
                "--duration",
                "0",
                "--no-noise",
            ],
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=10,
        )
        assert result.returncode == 0, result.stderr
        frames = [Frame.from_udp(receiver.recv(32)) for _ in db.messages]
    assert {f.identifier for f in frames} == {message.frame_id for message in db.messages}
    assert [f.sequence for f in frames] == list(range(len(db.messages)))
    for frame in frames:
        assert db.decode_message(frame.identifier, frame.payload)
