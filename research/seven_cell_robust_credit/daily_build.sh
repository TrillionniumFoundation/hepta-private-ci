#!/usr/bin/env bash
set -euo pipefail
umask 077
python3 -B - "$1" "$2" <<'PY'
from pathlib import Path
import sys
from artifact_set import build_pinned
name = "daily_cells"
build_pinned(Path(sys.argv[1]),Path(sys.argv[2]),{name:name},
             {"remainder":5},
             {name:"021ffb07ce732f8e4f41c373d12214c983b71480f701334d428d9af1e7d560d3"})
PY
