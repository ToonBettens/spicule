"""The circuit model: the circuit part of a SPICE deck as frozen dataclasses.

The rules a valid `Netlist` follows are numbered in `docs/ir-spec.md`, and the docstrings here cite them by id. Every
class is frozen, slotted and keyword-only. Tuples compare in order, and `meta` is ignored by `==`.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from decimal import Decimal
from enum import Enum
from typing import Literal, TypeGuard

_model = dataclass(frozen=True, slots=True, kw_only=True)

IDENTIFIER = r"[A-Za-z_][A-Za-z0-9_]*"

_IDENTIFIER = re.compile(IDENTIFIER)


def is_identifier(text: object) -> TypeGuard[str]:
    """Whether `text` is a `str` matching `IDENTIFIER`, the grammar of every name (F-2)."""
    return isinstance(text, str) and _IDENTIFIER.fullmatch(text) is not None


# --- Expressions ---


@_model
class Number:
    """An exact, finite number of at least 0 (F-3, F-5). A negative number is a `Neg` of its magnitude."""

    value: Decimal


@_model
class ParamRef:
    """A reference to a parameter, which must be in scope (A-4, A-5)."""

    name: str


@_model
class Neg:
    """The negation of `operand`."""

    operand: Expr


@_model
class Binary:
    """`left op right`, with `op` one of `+ - * /` (F-6). Power is the function `pow`."""

    op: Literal["+", "-", "*", "/"]
    left: Expr
    right: Expr


@_model
class Call:
    """A function of the expression grammar, with the right number of arguments (F-6)."""

    function: str
    args: tuple[Expr, ...]


Expr = Number | ParamRef | Neg | Binary | Call


@_model
class Expression:
    """A numeric expression, held as a tree. Text is only how writers print it and readers read it."""

    root: Expr


# --- Parameters ---


Value = Expression | str  # A `str` only on instances of external cells


@_model
class ParamDecl:
    """A parameter a subckt declares. Every parameter has a default, so no instance has to set it (A-5)."""

    name: str
    default: Expression  # Subckt parameters are numbers


@_model
class ParamValue:
    """A parameter value an instance sets (A-1 to A-4). Text only on instances of external cells."""

    name: str
    value: Value


# --- Connections ---


@_model
class Range:
    """A bus range: `msb` is the left index and `lsb` the right one, either may be larger. Expands left to right."""

    msb: int
    lsb: int


@_model
class Signal:
    """A port or internal net of a subckt, or a port of an external cell. With a range, even `<0:0>`, it is a bus."""

    name: str
    range: Range | None = None  # None: scalar signal


@_model
class SignalRef:
    """Bits of a port or internal signal of the containing subckt, as a piece of a connection (C-2, C-3)."""

    signal: str
    range: Range | None = None  # None: entire signal (all bits, 1 if refers to scalar)


@_model
class NoConnect:
    """`width` bits left open on purpose, as a piece of a connection. Writers give each bit a net of its own."""

    width: int


Piece = SignalRef | NoConnect


@_model
class Connection:
    """What one port of an instance connects to: pieces in canonical form, first piece to the port's first bit.

    Every port is connected exactly once (C-1), the widths add up to the port's (C-4), and the pieces are in their
    one canonical form (C-5).
    """

    port: str
    pieces: tuple[Piece, ...]


# --- Cells ---


@_model
class Meta:
    """Annotations that never affect meaning: `==`, hashing, validation and writer output other than comments ignore it.

    Attributes:
        origin: Where the node was made, as a human-readable string such as `"tb/tb_inv.py:30"`.
    """

    origin: str | None = None


@_model
class Instance:
    """An instance of a cell, which it names (D-1), inside a subckt (N-3)."""

    name: str
    cell: str
    connections: tuple[Connection, ...] = ()
    params: tuple[ParamValue, ...] = ()
    meta: Meta = field(default=Meta(), compare=False)


@_model
class Subckt:
    """A cell defined here: a subcircuit with its ports, parameters, internal signals and instances (N-1 to N-4)."""

    name: str
    ports: tuple[Signal, ...] = ()
    params: tuple[ParamDecl, ...] = ()
    signals: tuple[Signal, ...] = ()
    instances: tuple[Instance, ...] = ()
    meta: Meta = field(default=Meta(), compare=False)


class Element(Enum):
    """How a netlist calls an external cell, such as by the first letter of a SPICE instance line."""

    SUBCKT = "subckt"
    MOS = "mos"
    DIODE = "diode"
    BIPOLAR = "bipolar"
    RESISTOR = "resistor"
    CAPACITOR = "capacitor"
    INDUCTOR = "inductor"
    BUILTIN = "builtin"


@_model
class External:
    """A cell defined elsewhere: `element` says how a netlist calls it. Its parameters are open, so not declared."""

    name: str
    element: Element
    ports: tuple[Signal, ...] = ()
    meta: Meta = field(default=Meta(), compare=False)


Cell = Subckt | External


# --- Netlist ---


# A weakref slot lets the validator remember which netlist objects already passed (spicule.ir.validator).
@dataclass(frozen=True, slots=True, kw_only=True, weakref_slot=True)
class Netlist:
    """One or more top cells and every cell they use, each once, leaves first. Names are unique and final."""

    cells: tuple[Cell, ...] = ()


MODEL_CLASSES = (
    Number, ParamRef, Neg, Binary, Call, Expression, ParamDecl, ParamValue,
    Range, Signal, SignalRef, NoConnect, Connection, Meta, Instance, Subckt, External, Netlist,
)  # fmt: skip
