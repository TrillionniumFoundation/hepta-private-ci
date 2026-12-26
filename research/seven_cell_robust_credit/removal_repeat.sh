#!/usr/bin/env bash
set -euo pipefail
compiler=$1
nab=$2
prior=$3
work=$4
set -euo pipefail;export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python3 -B - "$compiler" "$work" <<'PY'
from pathlib import Path
import sys
from artifact_set import build_pinned
name="removal_cells"
build_pinned(Path(sys.argv[1]),Path(sys.argv[2]),{name:name},
             {"removal_first":4,"removal_next":6},
             {name:"046e49fe96493960034004bb3b57ae2e0ff490b1485b61739a0251dc599a881c"})
PY
cmp "$work/manifest.json" removal_kernel.json
python3 -B removal_study.py "$prior" "$work" "$nab" | cmp - removal_study.json
