#!/usr/bin/env bash
set -euo pipefail
umask 077
python3 -B - "$1" "$2" <<'PY'
from pathlib import Path
import sys
from artifact_set import build_pinned
name = "household_cells"
build_pinned(Path(sys.argv[1]),Path(sys.argv[2]),{name:name},
             {"household_risk":3},
             {name:"c22488e34700d3034971e3dd103124af234242ed9f2352334ddf1f6a349977b9"})
PY
