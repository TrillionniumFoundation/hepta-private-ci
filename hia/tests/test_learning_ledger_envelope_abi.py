#!/usr/bin/env python3
"""Complete read-only verification of the prerequisite joint Ledger byte gate."""
import sys
sys.dont_write_bytecode = True
from learning_ledger_gate import envelope_main

if __name__ == "__main__":
    raise SystemExit(envelope_main())
