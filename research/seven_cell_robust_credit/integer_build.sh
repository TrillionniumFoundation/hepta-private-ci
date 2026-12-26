#!/usr/bin/env bash
set -euo pipefail
umask 077
python3 -B - "$1" "$2" <<'PY'
from pathlib import Path
import sys
from artifact_set import build_pinned
name = "integer_cells"
build_pinned(Path(sys.argv[1]),Path(sys.argv[2]),{name:name},
             {"integer_term":4},
             {name:"2e2e5406affdb070e41bb7dc3c79eb68bcff77ca9a4908dcc9c1d0b26c75a45b"})
PY
