# Troubleshooting

| Symptom | Checks and recovery |
| --- | --- |
| Python command missing | Try `python3 --version` on Unix or `py -3 --version` on Windows. Install Python 3.11+ and open a new terminal. |
| Module missing | Activate the virtual environment and run `python -m pip install -r requirements.txt` using the same interpreter as the simulator. |
| Configuration error | Check the named YAML path, indentation, number types and accepted keys. Begin with a copy of the bundled YAML or a small override file. |
| CAN interface unavailable | Use `ip link show` on Linux. Use UDP or console on Windows/macOS. Check the network namespace if running in a container. |
| SocketCAN permission error | Confirm the interface exists, is up and is available inside your namespace. Have an administrator create the vcan device, then run the simulator under your normal account. |
| vcan setup fails | Install iproute2, verify kernel vcan support and check `ip -details link show dev vcan0`. A VM or container may require host-side setup. |
| UDP receiver gets nothing | Start the receiver first. Match the destination host and port to the receiver, and check address family, interface bind address and firewall. Try loopback to isolate LAN problems. |
| Separate virtual receiver gets nothing | python-can virtual connects peers within one process. Use UDP or Linux vcan between processes. |
| Dashboard stopped updating | Run `candump vcan0` or the UDP example to check frames. Check dropout flags, message rates, diagnostic-only shutdown mode and freshness timeout. |
| Incorrect CAN ID or DLC | Run `--list-messages`. Match standard 11-bit IDs, byte count and DBC revision. 0x120 is decimal 288. |
| DBC load or encode error | Use the bundled DBC to check the setup. With a replacement DBC, verify unique IDs, little-endian layout, frame length and signal names in the mapper. Regenerate and check docs after edits. |
| Incorrect scaling | Decode the raw payload once with cantools and compare to the protocol examples. Check signs, offsets and units, especially negative current during regen. |
| Hardware adapter unavailable | Check vendor drivers, channel and adapter permissions. Use a loopback or isolated bench. Console, UDP and Python virtual require no CAN hardware. |
| Unexpected vehicle behavior | Use `--no-noise --seed 42 --decoded` and examine the CSV. Check SOC, thermal state, scenario phase, input settings and fault logs. |
| CSV or log cannot open | Choose separate writable paths, with access to their parent directories. Close any program holding the CSV open. |
| Late frames | Reduce time scale, suppress console frames or reduce configured rates. CLI load warnings estimate CAN occupancy and the host may also be limited by output speed. |
