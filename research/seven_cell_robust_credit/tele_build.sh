#!/usr/bin/env bash
set -euo pipefail
compiler=$1
work=$2
set -euo pipefail;export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python3 -B - "$compiler" "$work" <<'PY'
from pathlib import Path
import sys
from artifact_set import build_pinned
name="tele_cells"
build_pinned(Path(sys.argv[1]),Path(sys.argv[2]),{name:name},
             {"tele_order":4,"tele_next":3,"tele_data":3},
             {name:"1dca5b6a85be2b389e28909eb6fb27e6400ae6f8e8a06b49319848cdc1e73226"})
PY
cmp "$work/manifest.json" tele_kernel.json
