"""Reviewed-directory entry for one future qualification child; not a supervisor."""
from pathlib import Path
import sys

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE))
from qualify_codec_v2 import main

if __name__ == "__main__":
    raise SystemExit(main())
