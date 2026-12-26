#!/usr/bin/env bash
set -euo pipefail
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python3 -B - "$1" "$2" <<'PY'
from pathlib import Path
import sys
from artifact_set import build_pinned
name = "duty_cells"
build_pinned(Path(sys.argv[1]),Path(sys.argv[2]),{name:name},
             {"duty_decide":4,"duty_factor":2,"duty_term":4},
             {name:"b0ba49cd3f1a03b9ec7aacd80bb3ac7bc9827fbe2e846df521cea4f3bab9252c"})
PY
cmp "$2/manifest.json" duty_kernel.json
