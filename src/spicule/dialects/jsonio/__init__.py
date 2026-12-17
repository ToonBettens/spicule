"""JSON files for looking at netlists and simulations, comparing them and keeping them.

The format is described in `ir-spec.md`, "The netlist file" and "The simulation file".
"""

from spicule.dialects.jsonio.reader import read
from spicule.dialects.jsonio.syntax import FormatError
from spicule.dialects.jsonio.writer import write

__all__ = ["FormatError", "read", "write"]
