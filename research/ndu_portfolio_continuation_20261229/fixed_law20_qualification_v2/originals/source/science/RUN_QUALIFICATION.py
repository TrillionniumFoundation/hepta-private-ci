"""Exact local bundle entry; no provider, retry, or transport allocation."""
from pathlib import Path
import sys

sys.dont_write_bytecode = True
BUNDLE = Path(__file__).resolve().parent
sys.path.insert(0, str(BUNDLE / "parent_source/science_repo"))
sys.path.insert(0, str(BUNDLE / "science_repo"))
from fixed_law_probability_qualification_v1.q_entry import main

if __name__ == "__main__":
    raise SystemExit(main())
