#!/usr/bin/env bash
set -euo pipefail
# Run in this directory with pinned compiler, public NAB clone and a fresh absolute path.
compiler=$1
nab=$2
work=$3
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python3 -B - "$compiler" "$work" <<'PY'
from pathlib import Path
import sys
from artifact_set import build_pinned
name="tandem_cells"
build_pinned(Path(sys.argv[1]),Path(sys.argv[2]),{name:name},
             {"tandem_margin":4,"tandem_initial":2,"tandem_final":3},
             {name:"eadfc1338d34e987134e7c66bc404f07b5f536622b1928493bc4aed74b8f57ff"})
PY
cmp "$work/manifest.json" tandem_kernel.json
python3 -B tandem_study.py "$work" "$nab" | cmp - tandem_study.json
