"""Portable entry for the frozen source package; no numerical work at import."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent / "science_repo"))
from f64_residual_qualification_v1.q_entry import main

if __name__ == "__main__":
    raise SystemExit(main())
