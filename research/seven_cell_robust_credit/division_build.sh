#!/usr/bin/env bash
set -euo pipefail
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python3 -B - "$1" "$2" <<'PY'
from pathlib import Path
import sys
from artifact_set import build_pinned
name = "division_cells"
build_pinned(Path(sys.argv[1]),Path(sys.argv[2]),{name:name},
             {"division_act":3},
             {name:"e15ae1df01d6d6c532733dd8da8c3d83f3a3cfe457b174b5206da678ac5f3cbe"})
PY
cmp "$2/manifest.json" division_kernel.json
