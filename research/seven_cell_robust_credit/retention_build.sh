#!/usr/bin/env bash
set -euo pipefail
umask 077
python3 -B - "$1" "$2" <<'PY'
from pathlib import Path
import sys
from artifact_set import build_pinned
name = "retention_cells"
build_pinned(Path(sys.argv[1]),Path(sys.argv[2]),{name:name},
             {"retention_score":4},
             {name:"248575305e24011ef3fca75a896e9adf4fb77dad804f5a3c3681a5504949a3a7"})
PY
