#!/usr/bin/env bash
set -euo pipefail
umask 077
python3 -B - "$1" "$2" <<'PY'
from pathlib import Path
import sys
from artifact_set import build_pinned
name = "rangemem_cells"
build_pinned(Path(sys.argv[1]),Path(sys.argv[2]),{name:name},
             {"merge_pair":4,"target_range":5},
             {name:"a7521213ce802b3d3155d7b542fe611ebd71761818928d6b2ed1917d23bbaf14"})
PY
