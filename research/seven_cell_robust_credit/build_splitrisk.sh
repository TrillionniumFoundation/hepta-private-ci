#!/usr/bin/env bash
set -euo pipefail
umask 077
python3 -B - "$1" "$2" <<'PY'
from pathlib import Path
import sys
from artifact_set import build_pinned
name = "splitrisk_cells"
build_pinned(Path(sys.argv[1]),Path(sys.argv[2]),{name:name},
             {"downside_rank":3},
             {name:"895552a0d07ed85a877aa883b0a50ca2384ffe11fc28f5c12e21900822b66996"})
PY
