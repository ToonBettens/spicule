"""Simulator built-ins, declared as external cells."""

from spicule.hdl.external import BUILTIN, External


def builtin(name: str, ports: str) -> External:
    """A simulator built-in with these ports. It has no source line, since no design declares it."""
    cell = External(name, BUILTIN, ports)
    cell.source = None
    return cell
