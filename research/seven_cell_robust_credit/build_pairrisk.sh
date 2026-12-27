#!/usr/bin/env bash
set -euo pipefail
umask 077
python3 -B - "$1" "$2" <<'PY'
from pathlib import Path
import sys
from artifact_set import build_pinned
name = "pairrisk_cells"
build_pinned(Path(sys.argv[1]),Path(sys.argv[2]),{name:name},
             {"pair_gate":3,"risk_mid":2},
             {name:"cb0cb81fe7d2d2704e7cdda566b4cae10e7cd234876b7e9aac9edb2a482a3833"})
PY
