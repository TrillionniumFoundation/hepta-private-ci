#!/usr/bin/env bash
# Run in this laboratory after traffic_repeat.sh with absolute paths.
set -euo pipefail
compiler=$1
nab=$2
traffic=$3
work=$4
mkdir -m 700 "$work"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONHASHSEED=0
python3 -B - "$compiler" "$work/kernel" <<'PY'
from pathlib import Path
import sys
from artifact_set import build_pinned
key = "pending_cells"
build_pinned(Path(sys.argv[1]),Path(sys.argv[2]),{key:key},{"pending_span":2},
             {key:"83dd658bffdb01e4e71399fa493d7badd8d451c621c8044d275f3ad7e2989ca0"})
PY
cmp "$work/kernel/manifest.json" pending_kernel.json
python3 -B pending_checks.py "$work/kernel" | cmp - pending_checks.json
python3 -B pending_replay.py "$nab" "$traffic" "$work/kernel" | cmp - pending_replay.json
printf 'Numerical limits and collateral replays verified.\n'
