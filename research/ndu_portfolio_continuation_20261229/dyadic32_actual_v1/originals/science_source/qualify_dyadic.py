"""Future execution entry; no execution during SOURCE_ONLY authoring."""
from pathlib import Path
import sys

if __name__ == "__main__":
    root = Path(__file__).resolve().parent
    sys.path.insert(0, str(root / "science_repo"))
    from dyadic_endpoint_qualification_v2.q_entry import main
    raise SystemExit(main())
