#!/usr/bin/env python3
"""No-isqrt saved source/actor/graph route checks, before the separate original gate."""
import sys
from pathlib import Path
sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'source')]
from wa_io import cli
from wa_route import verify_route
if __name__ == '__main__': cli('route', verify_route)

