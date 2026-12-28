"""Termination probe for a temporary simulated database only."""
import os
import sys

from .codec import HEADER
from .ledger import Ledger


def main(path, stage):
    if stage not in ("before", "after"):
        raise ValueError("wrong termination point")
    packet = sys.stdin.buffer.read(HEADER.size+33)
    if len(packet) != HEADER.size+32:
        raise ValueError("expected a withdrawal frame")
    def terminate(phase):
        if phase == stage:
            os._exit(71 if phase == "before" else 72)
    with Ledger(path) as opened:
        opened.apply(packet, terminate)
    raise RuntimeError("termination not reached")


if __name__ == "__main__":
    main(*sys.argv[1:])
