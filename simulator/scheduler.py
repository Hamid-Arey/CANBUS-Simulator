"""Drift-free message deadlines and conservative Classical CAN load estimates."""

import heapq
from collections.abc import Iterator

import cantools


# Standard frame with intermission, plus worst-case stuffing on SOF through CRC.
def frame_bits(payload_length: int) -> int:
    """Estimate an upper-bound frame length including intermission."""
    return 47 + 8 * payload_length + (33 + 8 * payload_length) // 4


def utilization(
    db: cantools.database.Database, rates: dict, bitrate: int, scale: float = 1
) -> float:
    """Return estimated bus occupancy as a fraction of nominal bitrate."""
    return (
        scale
        * sum(
            frame_bits(db.get_message_by_name(name).length) * rate for name, rate in rates.items()
        )
        / bitrate
    )


def deadlines(rates: dict[str, float]) -> Iterator[tuple[float, list[str]]]:
    """Yield batches at phase-aligned deadlines relative to simulation start."""
    pending = [(0.0, name, 0) for name, rate in rates.items() if rate > 0]
    heapq.heapify(pending)
    while pending:
        timestamp = pending[0][0]
        names = []
        while pending and pending[0][0] == timestamp:
            _, name, index = heapq.heappop(pending)
            names.append(name)
            index += 1
            heapq.heappush(pending, (index / rates[name], name, index))
        yield timestamp, names
