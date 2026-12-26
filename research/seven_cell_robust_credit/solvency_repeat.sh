#!/usr/bin/env bash
set -euo pipefail
compiler=$1
work=$2
set -euo pipefail;export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python3 -B - "$compiler" "$work" <<'PY'
from pathlib import Path
import sys
from artifact_set import build_pinned
name="solvency_cells"
build_pinned(Path(sys.argv[1]),Path(sys.argv[2]),{name:name},
             {"solvency_step":4},
             {name:"64820698feea230bd722bb7091bae63a1b291a789368e40079b067376f564b32"})
PY

cmp "$work/manifest.json" solvency_kernel.json
python3 -B solvency.py "$work" | cmp - solvency.json
