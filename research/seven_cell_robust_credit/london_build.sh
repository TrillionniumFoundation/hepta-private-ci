#!/usr/bin/env bash
set -euo pipefail
umask 077
python3 -B - "$1" "$2" <<'PY'
from pathlib import Path
import sys
from artifact_set import build_pinned
name = "london_cells"
build_pinned(Path(sys.argv[1]),Path(sys.argv[2]),{name:name},
             {"london_cost":5},
             {name:"fba484985bd713b431fbb8d3d775e1f09ead3fb8f4fb8e6d0cffb0367dcbf1e7"})
PY
