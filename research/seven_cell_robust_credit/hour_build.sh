#!/usr/bin/env bash
set -euo pipefail
umask 077
python3 -B - "$1" "$2" <<'PY'
from pathlib import Path
import sys
from artifact_set import build_pinned
name = "hour_cells"
build_pinned(Path(sys.argv[1]),Path(sys.argv[2]),{name:name},
             {"day_quota":4,"cache_risk":4,"accumulate":3},
             {name:"e5b2da42a9056d3c7ab438e90631acca42362303a21577e53a86c744d3c683e2"})
PY
