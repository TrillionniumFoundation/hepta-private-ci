#!/usr/bin/env bash
set -euo pipefail
compiler=$1
work=$2
set -euo pipefail;export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python3 -B - "$compiler" "$work" <<'PY'
from pathlib import Path
import sys
from artifact_set import build_pinned
name="set_value_cells"
build_pinned(Path(sys.argv[1]),Path(sys.argv[2]),{name:name},
             {"set_value_term":3,"set_value_length":2,"set_value_admit":4},
             {name:"f464a86b534c6e8e1051d11307010f2f8f07cbd061d8271fe7ad9dca8072580e"})
PY
cmp "$work/manifest.json" set_value_kernel.json
