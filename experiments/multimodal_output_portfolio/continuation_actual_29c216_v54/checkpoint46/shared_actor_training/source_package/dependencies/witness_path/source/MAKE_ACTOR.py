#!/usr/bin/env python3
"""Finite source actor over saved current metadata; never reads GRAPH or rewards."""
import sys
from pathlib import Path
sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'source')]
from wa_io import cli
from wa_actor import make_actor
if __name__ == '__main__': cli('actor', make_actor)

