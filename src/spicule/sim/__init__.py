"""What to do with a circuit: models to load, analyses to run, what to save.

Apart from the IR, because the same circuit also goes to LVS. Depends only on `spicule.ir`. Starting a simulator,
knowing where PDK files are, and reading results are not part of this package: a deck is plain text.
"""

from spicule.sim.model import Analysis, Include, Options, Param, Raw, Simulation, SimulationError, SimValue
from spicule.sim.validator import validate

__all__ = ["Analysis", "Include", "Options", "Param", "Raw", "SimValue", "Simulation", "SimulationError", "validate"]
