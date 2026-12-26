#!/usr/bin/env bash
set -euo pipefail
compiler=$1
work=$2
set -euo pipefail;export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python3 -B - "$compiler" "$work" <<'PY'
from pathlib import Path
import sys
from artifact_set import build_pinned
name="slot_cells"
build_pinned(Path(sys.argv[1]),Path(sys.argv[2]),{name:name},
             {"slot_decay":2,"slot_share":2,"slot_draw":3},
             {name:"b37d0b25eaa01a4adb47acccf31f29d77809a045ea066a57fe9671fd910bb454"})
PY
cmp "$work/manifest.json" slot_kernel.json
