"""External cells: PDK devices, foreign subcircuits and simulator built-ins.

An external cell is defined elsewhere, in a PDK, an IP netlist or the simulator, so its definition is never written.
It declares only its name, how a netlist calls it (`element`) and its ports in pin order. A PDK package is a list of
these::

    nch = h.External("nch", h.MOS, "d g s b")
    sram = h.External("sram", h.SUBCKT, "addr[5:0] clk")
    bits = h.External("bits", h.SUBCKT, [f"d{i}" for i in range(4)])

    mn = nch(l=16e-9, nfin=4)(d=y, g=a, s=vss, b=vss)

Its parameters belong to the PDK or the simulator, with their defaults and which ones are required, so they are not
declared and any may be set. A `str` is a text value, anything else a number. Simulator built-ins are in
`spicule.hdl.builtins`.
"""

import re
from collections.abc import Sequence
from typing import Any

from spicule import ir
from spicule.hdl.nets import Port
from spicule.hdl.params import HdlValue, Param, to_value
from spicule.hdl.source import HdlError, Source, caller, check_identifier
from spicule.hdl.subckt import CellInfo

SUBCKT = ir.Element.SUBCKT
MOS = ir.Element.MOS
DIODE = ir.Element.DIODE
BIPOLAR = ir.Element.BIPOLAR
RESISTOR = ir.Element.RESISTOR
CAPACITOR = ir.Element.CAPACITOR
INDUCTOR = ir.Element.INDUCTOR
BUILTIN = ir.Element.BUILTIN


_PORT = re.compile(rf"({ir.IDENTIFIER})(?:\[([0-9]+):([0-9]+)\])?")


def _parse_ports(text: str, source: Source | None) -> list[Port]:
    """Ports from their names, a bus with its range: `addr[5:0] clk vdd vss`."""
    ports = []
    for word in text.split():
        match = _PORT.fullmatch(word)
        if match is None:
            raise HdlError(f"port {word!r}: write a name, or a bus as name[msb:lsb]", source)
        name, msb, lsb = match.groups()
        ports.append(Port(name=name) if msb is None else Port(name=name, msb=int(msb), lsb=int(lsb)))
    return ports


class External(CellInfo):
    """A cell defined elsewhere, known by its interface only. See `spicule.hdl.external`.

    Calling it with parameters gives a `CellCall`, as for a subckt. Any parameter may be set: a `str` is a text
    value, anything else a number or an expression.

    Args:
        name: The cell's name in the netlist, exactly as the PDK or simulator spells it.
        element: How a netlist calls the cell: `h.SUBCKT`, `h.MOS`, `h.DIODE`, `h.BIPOLAR`, `h.RESISTOR`,
            `h.CAPACITOR`, `h.INDUCTOR` or `h.BUILTIN`. A CDL netlist, for example, starts an instance line with
            `X`, `M`, `D`, `Q`, `R`, `C` or `L` accordingly.
        ports: The ports in pin order, as one string such as `"d g s b"` or `"addr[5:0] clk"`, or as a list that
            may mix such strings with `h.Port(name=...)`.

    Raises:
        HdlError: A name that isn't an identifier, an unknown element, a malformed or repeated port.
    """

    def __init__(self, name: str, element: ir.Element, ports: str | Sequence[str | Port] = ()):
        self.source = caller()
        self.name = check_identifier(name, "cell name", self.source)
        if not isinstance(element, ir.Element):
            raise HdlError(f"element must be one of h.SUBCKT, h.MOS, ..., h.BUILTIN, got {element!r}", self.source)
        self.element = element
        self.params: dict[str, Param] = {}
        self.ports: dict[str, Port] = {}
        items = [ports] if isinstance(ports, str) else ports
        parsed = [p for item in items for p in (_parse_ports(item, self.source) if isinstance(item, str) else [item])]
        for port in parsed:
            if not isinstance(port, Port) or port.name is None:
                raise HdlError(f"ports of an external cell are strings or h.Port(name=...), got {port!r}", self.source)
            if port.name in self.ports:
                raise HdlError(f"external cell {name}: duplicate port {port.name!r}", self.source)
            port.__set_name__(self, port.name)
            self.ports[port.name] = port

    def check_params(self, values: dict[str, Any], source: Source | None) -> dict[str, HdlValue]:
        """Any parameter may be set, as a number or a text."""
        checked: dict[str, HdlValue] = {}
        for name, value in values.items():
            check_identifier(name, "parameter name", source)
            checked[name] = to_value(value, f"parameter {name} of {self.name}", source)
        return checked

    def to_ir(self, origin: str | None = None) -> ir.External:
        """The cell in the IR, with `origin` as its source line."""
        return ir.External(
            name=self.name,
            element=self.element,
            ports=tuple(port.to_decl() for port in self.ports.values()),
            meta=ir.Meta(origin=origin),
        )

    def __repr__(self) -> str:
        return f"External({self.name})"
