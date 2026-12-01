"""State values shared by the model and the development protocol."""

from enum import IntEnum


class LaunchState(IntEnum):
    """Launch control progression."""

    DISABLED = 0
    STANDBY = 1
    ARMED = 2
    ACTIVE = 3
    COMPLETED = 4
    FAULT = 5


class DriveMode(IntEnum):
    """Dashboard drive mode."""

    OFF = 0
    NORMAL = 1
    RACE = 2
    LAUNCH = 3
