#!/usr/bin/env sh
set -eu
channel=${1:-vcan0}
sudo modprobe vcan
if ! ip link show dev "$channel" >/dev/null 2>&1; then
    sudo ip link add dev "$channel" type vcan
fi
if ! ip -details link show dev "$channel" | grep -Eq '^[[:space:]]+vcan([[:space:]]|$)'; then
    printf '%s\n' "$channel is not a virtual CAN interface" >&2
    exit 1
fi
sudo ip link set up dev "$channel"
