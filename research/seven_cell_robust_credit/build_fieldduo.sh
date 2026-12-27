#!/usr/bin/env bash
set -euo pipefail
umask 077
python3 -B - "$1" "$2" <<'PY'
from pathlib import Path
import sys
from artifact_set import build_pinned
name = "fieldduo_cells"
build_pinned(Path(sys.argv[1]), Path(sys.argv[2]), {name: name},
             {"field_duo": 4}, {name: "04f076dd6151dedcbf8f88b1842cbf8d1fe3847de0591e784f0a4c2e1ae72533"})
PY
