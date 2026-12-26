#!/usr/bin/env bash
set -euo pipefail
umask 077
python3 -B - "$1" "$2" <<'PY'
from pathlib import Path
import sys
from artifact_set import build_pinned
name = "meter_cells"
build_pinned(Path(sys.argv[1]),Path(sys.argv[2]),{name:name},
             {"meter_rank":6},
             {name:"0023115097d4c5b60ff91924ec91506694bbed20f92db619a8d1790bde27d18b"})
PY
