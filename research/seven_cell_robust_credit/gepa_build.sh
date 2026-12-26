#!/usr/bin/env bash
set -euo pipefail
compiler=$1
work=$2
set -euo pipefail;export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python3 -B - "$compiler" "$work" <<'PY'
from pathlib import Path
import sys
from artifact_set import build_pinned
name="gepa_cells"
build_pinned(Path(sys.argv[1]),Path(sys.argv[2]),{name:name},
             {"gepa_parent_key":3,"gepa_choose":5},
             {name:"8cdd20c7c02a094ed40a840dd8d1f6ff55dcc3a9785d72b7849da73b5cbf39fc"})
PY
cmp "$work/manifest.json" gepa_kernel.json
