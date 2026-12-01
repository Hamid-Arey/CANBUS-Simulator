"""Shared test configuration and DBC fixtures."""

import pytest

from simulator.configuration import load_configuration
from simulator.constants import ROOT
from simulator.telemetry import load_database


@pytest.fixture
def config():
    """Use noiseless defaults for physics and protocol assertions."""
    return load_configuration(overrides={"no_noise": True})


@pytest.fixture(scope="session")
def db():
    """Load the project DBC once for the test session."""
    return load_database(ROOT / "config/racecar.dbc")
