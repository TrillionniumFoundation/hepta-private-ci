#!/usr/bin/env bash
set -euo pipefail
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python3 -B - "$1" "$2" <<'PY'
from pathlib import Path
import sys
from artifact_set import build_pinned
name = "recursive_cells"
build_pinned(Path(sys.argv[1]),Path(sys.argv[2]),{name:name},
             {"recursive_discount":2,"recursive_clip":5},
             {name:"a9c6d4f13526a7c0b544244ac0533590ddc2ebbad00b97b9adacb1e0b6dca450"})
PY
cmp "$2/manifest.json" recursive_kernel.json
