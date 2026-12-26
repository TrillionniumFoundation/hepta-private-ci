#!/usr/bin/env bash
set -euo pipefail
compiler=$1
work=$2
set -euo pipefail;export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python3 -B - "$compiler" "$work" <<'PY'
from pathlib import Path
import sys
from artifact_set import build_pinned
name="context_cells"
build_pinned(Path(sys.argv[1]),Path(sys.argv[2]),{name:name},
             {"context_route":2,"context_bit":2},
             {name:"854bd90c45d570c5aad0dc408a319456ba2f089f467c8d8b6700286822c3413c"})
PY
cmp "$work/manifest.json" context_kernel.json
