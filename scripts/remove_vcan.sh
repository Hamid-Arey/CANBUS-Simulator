#!/usr/bin/env sh
set -eu
channel=${1:-vcan0}
if ! ip -details link show dev "$channel" | grep -Eq '^[[:space:]]+vcan([[:space:]]|$)'; then
    printf '%s\n' "$channel is missing or is not a virtual CAN interface" >&2
    exit 1
fi
sudo ip link delete dev "$channel"
