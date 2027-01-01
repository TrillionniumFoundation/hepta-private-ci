"""No candidate is imported before the bounded qualification admission."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "parent_source" / "science_repo"))
sys.path.insert(0, str(ROOT / "science_repo"))
from fixed_law_multimodal_qualification_v1.q_entry import main

if __name__ == "__main__":
    raise SystemExit(main())
