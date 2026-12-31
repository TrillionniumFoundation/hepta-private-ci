#!/usr/bin/env python3
"""Joint original-Rust byte qualification for both persistent Ledger codecs."""
import sys
sys.dont_write_bytecode = True
from learning_ledger_gate import event_main

if __name__ == "__main__":
    raise SystemExit(event_main())
