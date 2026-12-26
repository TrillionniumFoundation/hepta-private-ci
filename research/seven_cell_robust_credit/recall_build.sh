#!/usr/bin/env bash
set -euo pipefail
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python3 -B - "$1" "$2" <<'PY'
from pathlib import Path
import sys
from artifact_set import build_pinned
name = "recall_cells"
build_pinned(Path(sys.argv[1]),Path(sys.argv[2]),{name:name},
             {"recall_weight":3},
             {name:"92c63c9316cc305a3e1b40ea3efbe176d605c20550f118806c6dd9f83e09f998"})
PY
cmp "$2/manifest.json" recall_kernel.json
