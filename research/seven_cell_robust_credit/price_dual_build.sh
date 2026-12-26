#!/usr/bin/env bash
set -euo pipefail
umask 077
python3 -B - "$1" "$2" <<'PY'
from pathlib import Path
import sys
from artifact_set import build_pinned
name = "price_dual_cells"
build_pinned(Path(sys.argv[1]),Path(sys.argv[2]),{name:name},
             {"dual_key":6},
             {name:"aca08360f93e11e9ff7c4a654aee16e5141c0fb6ce9a29efaa5aa8953dacd5d1"})
PY
