#!/usr/bin/env python3
"""Saved original extraction only. No actual inputs are embedded in this source."""
import sys
from pathlib import Path
sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'source'), str(ROOT / 'vendor_ds')]
from wa_io import cli
from wa_extract import extract
if __name__ == '__main__': cli('extract', extract)

