#!/usr/bin/env bash
compiler=$1
work=$2
set -euo pipefail;export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python3 -B - "$compiler" "$work" <<'PY'
from pathlib import Path
import sys
from artifact_set import build_pinned
name="project_cells"
build_pinned(Path(sys.argv[1]),Path(sys.argv[2]),{name:name},
             {"project_threshold":3,"project_priority":4},
             {name:"2c1b8fe90dd90db48cde84edaa299623d3a35c89578efbe642c0322da9b0b374"})
PY
cmp "$work/manifest.json" project_kernel.json
