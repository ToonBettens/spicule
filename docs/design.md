# Design

How the package is layered, and why the IR looks the way it does.
`ir-spec.md` holds the rules themselves.

## Four layers

```
designer's Python  ->  spicule.hdl        subckts, nets, parameters, generators
                           |  elaborate
                           v
                       spicule.ir         the resolved circuit: frozen dataclasses, a validator
                           |
                           v
                       spicule.sim        what to do with a circuit: includes, options, analyses
                           |
                           v
text               <-  spicule.dialects   spectre, cdl, jsonio
```

| Layer | Holds | Depends on |
| --- | --- | --- |
| `spicule.hdl` | What designers write: subckts, nets, parameters, generators | `ir` |
| `spicule.ir` | The resolved circuit: frozen dataclasses and a validator | nothing |
| `spicule.sim` | What to do with a circuit: includes, options, analyses | `ir` |
| `spicule.dialects` | Text formats: `spectre`, `cdl`, `jsonio` | `ir`, `sim` |

Dependencies point one way, and a test checks every import against this table.
The IR depends on nothing, so a tool that only reads netlists never loads the
HDL. The HDL is one producer of the IR, and a netlist reader would be another.

**The IR is the contract.** Everything the HDL offers, such as generators,
loops, partial calls and errors that point at Python lines, is resolved before
the IR. Everything a dialect needs, such as escaping, element letters or a
ground node `0`, is applied after it. So the IR models circuit concepts
properly, and a dialect is only how they are spelled. A limitation of SPICE or
of a tool, such as no buses, case folding or line order, is handled by the
writer for that tool, never by bending the IR.

## What belongs in the IR

The IR holds everything the circuit part of a deck needs, such as subcircuits,
instances, nets and parameters, in the structure it should have. Not the
simulator's flat internal form, because hierarchy, expressions and names must
survive. Not the simulation setup either, because the same circuit goes to LVS.

For every concept the same test decides:

1. Every consumer would compute it the same way: the producer resolves it once.
   Generators, loops, build parameters and the choice of names stay in the HDL.
2. A consumer needs it and can't derive it: it is in the IR.
3. A consumer can derive it cheaply: it is left out.
4. Only one dialect or tool has it: it is a writer option, not IR.

What is left out, and why:

| Concept | Why not | Where instead |
| --- | --- | --- |
| Analyses, options, saves, includes, temperature, corners | Setup of one simulation, not the circuit | `spicule.sim` |
| The reference node, ground | Which net is the reference is a fact about a simulation | `Simulation.ground` names a net of the top cell |
| Global nets | Hidden wiring. Ports say the same thing explicitly | Ports |
| Libraries, namespaces | Names are unique and final | Naming in the HDL, such as generator name formats |
| The top cell | Derivable: the cells nobody instantiates | `Simulation.top` |
| Purpose (layout or simulation) | The same netlist goes to every writer | Which writer is called |
| Port direction | No consumer. Analog pins are mostly bidirectional | An optional field later, an additive change |

Three principles shape the rest, in this order:

1. **Wrong states can't be represented.** A rule enforced by the shape of the
   data beats a rule the validator has to check.
2. **One representation per circuit.** Equal circuits are equal values, so `==`
   is circuit equality and a JSON file is a stable form to compare.
3. **Fewest rules.** Each rule is something every producer must get right.

## Cells and names

A netlist is a flat list of cells, and an instance names its cell. This is the
shape of every netlist format. An instance that held the cell object itself
would make shared cells explode `==` and hashing, and changing one cell would
mean rebuilding every cell above it.

**Names are unique and final.** The producer settles them, and writers print
them as they are. The HDL never renames a cell to make it unique: two different
cells with one name are an error, and a generator's name format names each cell
it builds. A clash with a name inside foreign IP is solved by naming the cell
differently. Names follow one portable alphabet, `[A-Za-z_][A-Za-z0-9_]*`, legal
unescaped in Spectre, CDL and GDS, so no writer needs escaping rules for names.
Keywords and case folding are a writer's concern.

**Cells come leaves first.** Define before use excludes cycles in the same rule,
and lets every writer emit in one pass. The HDL produces that order anyway.

**Ports and internal signals are apart.** `ports` is the pin list in pin order,
and `signals` holds only internal nets, which must be declared. Declaring them
catches typos, and a bus needs a declared range anyway.

**Two kinds of cell.** A `Subckt` is defined here. An `External` is only an
interface, for a PDK device, an IP block or an element of the simulator. Its
`element` says how a netlist calls it. Spectre resolves a name itself and
ignores this, but CDL makes the writer choose the element letter, and
`M1 ... nch` and `X1 ... nch` are different statements. Which one is right
depends on the PDK's model files, which aren't in the IR, so it has to be
recorded. One declaration then serves both writers.

**Built-ins belong to a dialect.** The IR knows no list of sources or ideal
elements, because it must fit a simulator with barely any built-ins. A portable
set would make spicule own the meaning of every source and translate it per
simulator, where pulse parameters, sine phase units and AC conventions differ.
So each dialect declares its own built-ins under the simulator's names, and its
writer rejects names it doesn't know. A testbench with built-ins is tied to one
simulator, as its setup already is. Designs without them stay portable.

## Nets and connections

**A bus has a range, not a width.** `Range(msb, lsb)` keeps both the index
offset and the order: `d<3:0>` and `d<0:3>` are different pin lists, and
layout pin names such as `d<3>` must match. Indexing in the HDL uses these bit
names, not Python positions, so a reversed range can't arrive unnoticed.

**A connection is a list of pieces in one canonical form.** A piece is some bits
of a net, or bits left open. The same wiring could be written as pieces in many
ways, so the form is fixed: the longest runs, left to right. Equal wiring is
then equal data, `==` needs no expansion into bits, and the JSON is identical.
Every producer calls `canonical_pieces()`, so the rule costs nothing in
practice.

**Connections are by port name.** Positional connections are an HDL shortcut,
resolved before the IR, and named ones give errors such as "port `d` of `inv`".
Every port is connected exactly once: a missing port is an error, never an
implicit open.

**Open on purpose is explicit.** `NoConnect` records design intent, which a
floating-net check needs. Writers give each open bit a net of its own, so open
pins never short. A net that floats otherwise is a warning, not an error: a
spare net is harmless while editing.

**No ground, no global nets.** Every connection goes through ports, and a
testbench wires its ground net explicitly. Which net is the reference is a fact
about a simulation, so `Simulation.ground` names it and the Spectre writer
writes it as `0`.

## Parameters and values

**Subckt parameters are numbers with defaults.** Every parameter a subckt
declares has a default, so no instance has to set one, and every subckt can be
written in every dialect, CDL included, which has no required parameters. A text
choice that differs between uses is fixed per design, so a generator takes it as
a build parameter and writes the literal text on the device. That works in every
dialect and shows the real value in the netlist.

**External cells declare no parameters.** Their parameters belong to the PDK or
the simulator, with their defaults and which ones are required, and those reject
unknown names themselves. An instance sets what it needs, as a number or a text,
and the simulator reports a missing parameter by instance name. Subckt
parameters stay closed: there the cell is ours, and a misspelt parameter is a
bug.

**Multiplicity `m` is an ordinary parameter.** A subckt that accepts it declares
it. Spectre's implicit `m` on subcircuits is a writer detail.

**Numbers are exact.** They are `Decimal`s, so `1.5e-6 == 0.0000015`, and a
generator's arithmetic doesn't round. A float from Python goes through its
shortest text, so `16e-9` stays exactly that. There are no scale factors,
because tools disagree on them: Calibre reads `M` as milli, other tools as mega.
Writers print engineering notation, where every exponent maps to a familiar
prefix and equal numbers always print the same.

**Every value is an expression.** A plain number is the smallest one, so there
is one representation for "2". An expression is a tree, not text: text would
need the same parser in the validator and in every writer. A number is never
negative, and negation is always `Neg`, since otherwise `-1` would have two
trees. A unary `+` is dropped for the same reason.

**Functions are the ones every dialect shares.** `abs`, `sqrt`, `exp`, `ln`,
`log10`, `min`, `max` and `pow` mean the same in every tool. `log` is left out
because tools disagree on its base. Power is the function `pow`, not an
operator, so it has one spelling everywhere and no precedence rules.

**Instance expressions only see their own cell.** A value on an instance refers
only to parameters of the subckt it is in, and a default only to parameters
declared before it. Nothing is inherited silently from an enclosing scope, the
order of evaluation is obvious, and there are no cycles.

## Metadata

Cells and instances carry a `meta` with `origin`, the line that made them, so
that a written netlist can point back to its Python. Only those two have it,
because they are what a hierarchical path consists of and what becomes a
statement in a netlist. `origin` is a plain string the producer writes, so each
producer defines its own notion of location. `Meta` never affects meaning:
anything that changes output other than comments is a regular field.

## Simulations

A simulation is a structure of its own, next to the IR, because the same
circuit goes to LVS untouched. It names the netlist's top cell, its ground net,
the files to include, the options, the saves and the analyses.

Analyses and options are open: one `Analysis` class holds any type, with any
parameters. The simulator owns the types and their parameters, so a class per
analysis would copy its manual and lag behind it. A writer refuses a type its
dialect doesn't know, and the simulator catches a wrong parameter name. Text the
structure doesn't cover, such as a `statistics` block, goes in as raw text.

## Writers

A writer validates first, and writes only valid input. Each checks what its
dialect can't express, such as a keyword as a name, names that differ only in
case for CDL, or an unknown built-in, and refuses it with `WriterError`. Bus
bits become separate nets, spelled per dialect.

A netlist is always written as a library of subcircuits, with nothing at the
top level. A deck to run is a simulation: the subcircuits below its top cell,
then the top cell's instances. CDL takes netlists only, since LVS has no
analyses.

The JSON module is `jsonio`, not `json`, so that it doesn't shadow the standard
library in user code.
