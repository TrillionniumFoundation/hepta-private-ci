#!/usr/bin/env python3
"""One bounded new interval witness run; separate from any original DS execution."""
import sys
from pathlib import Path
sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'source')]
from wa_io import cli
from wa_witness import make_witness
if __name__ == '__main__': cli('witness', make_witness)

