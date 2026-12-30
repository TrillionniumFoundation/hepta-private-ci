#!/usr/bin/env python3
import sys
from pathlib import Path
sys.dont_write_bytecode=True
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'source'),str(ROOT/'dependencies/witness_path/source'),
              str(ROOT/'dependencies/witness_path/vendor_ds')]
from at_io import cli
from at_saved import verify
if __name__=='__main__':cli('saved',verify)
