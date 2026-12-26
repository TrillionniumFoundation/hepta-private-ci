#!/usr/bin/env bash
set -euo pipefail
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python3 -B - "$1" "$2" <<'PY'
from pathlib import Path
import sys
from artifact_set import build_pinned
name = "sharp_cells"
build_pinned(Path(sys.argv[1]),Path(sys.argv[2]),{name:name},
             {"sharp_band":6,"sharp_score":3,"sharp_sizes":4},
             {name:"8214a1fdc43dd8c5a093a90c400afc4d43dc0d162f796846a237e5c0e385aa36"})
PY
cmp "$2/manifest.json" sharp_kernel.json
