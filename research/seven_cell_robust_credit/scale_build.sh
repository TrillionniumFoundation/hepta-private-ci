#!/usr/bin/env bash
set -euo pipefail
umask 077
python3 -B - "$1" "$2" <<'PY'
from pathlib import Path
import sys
from artifact_set import build_pinned
name = "scale_cells"
build_pinned(Path(sys.argv[1]),Path(sys.argv[2]),{name:name},
             {"scale_act":5},
             {name:"07b94162c0c440ee658d2e2944ed32677d7ca0d18e4ef573cb7fc00cd358106d"})
PY
