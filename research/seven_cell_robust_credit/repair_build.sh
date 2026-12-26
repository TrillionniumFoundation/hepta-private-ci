#!/usr/bin/env bash
set -euo pipefail
compiler=$1
work=$2
set -euo pipefail;export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python3 -B - "$compiler" "$work" <<'PY'
from pathlib import Path
import sys
from artifact_set import build_pinned
name="repair_cells"
build_pinned(Path(sys.argv[1]),Path(sys.argv[2]),{name:name},
             {"repair_project":3},
             {name:"5c4c94c613c56ff7dad50cf03478154780f003ebbf78242e79eccaa08ecccfc9"})
PY
cmp "$work/manifest.json" repair_kernel.json
