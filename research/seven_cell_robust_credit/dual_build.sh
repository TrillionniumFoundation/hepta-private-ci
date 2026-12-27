#!/usr/bin/env bash
set -euo pipefail
umask 077
python3 -B - "$1" "$2" <<'PY'
from pathlib import Path
import sys
from artifact_set import build_pinned
name = "dual_cells"
build_pinned(Path(sys.argv[1]),Path(sys.argv[2]),{name:name},
             {"prefer":5},
             {name:"796a8bddb361439e2d1ef7e63d16e503d03e655c226f8136cbe2b8bcbcda376c"})
PY
