"""Run only after a separately approved exact RUN and process supervisor."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
sys.path[:0] = [str(ROOT / "science_repo"), str(ROOT / "candidate/science_repo"),
               str(ROOT / "reference/science_repo")]
from uniformization_qualification_v1.q_entry import main

if __name__ == "__main__":
    raise SystemExit(main())
