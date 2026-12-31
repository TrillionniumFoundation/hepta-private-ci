"""The only scientific entry; no provider or automatic retry."""
from pathlib import Path
import sys
sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "parent_source" / "science_repo"))
sys.path.insert(0, str(ROOT / "science_repo"))
from unsmoothed_head_bridge_qualification_v2.q_entry import main

if __name__ == "__main__":
    raise SystemExit(main())
