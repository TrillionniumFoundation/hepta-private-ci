#!/usr/bin/env bash
# Run from this directory after traffic_repeat.sh and pending_repeat.sh.
set -euo pipefail
compiler=$1
nab=$2
traffic=$3
pending=$4
work=$5
mkdir -m 700 "$work"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONHASHSEED=0
python3 -B - "$compiler" "$work/kernel" <<'PY'
from pathlib import Path
import sys
from artifact_set import build_pinned
k = "branch_cells"
build_pinned(Path(sys.argv[1]),Path(sys.argv[2]),{k:k},{"branch_fold":4,"branch_pick":2},
             {k:"f718288d8879f7fb85e1b76c1ab49290c426b2d699104722f0aa1f19276c8cb6"})
PY
cmp "$work/kernel/manifest.json" branch_kernel.json
for k in checks specific; do
    python3 -B "branch_$k.py" "$work/kernel" | cmp - "branch_$k.json"
done
for group in realTraffic realAdExchange; do
    python3 -B branch_trial.py "$group" "$nab" "$traffic" "$work/kernel" "$pending/kernel" | cmp - "branch_$group.json"
    printf '%s matched\n' "$group"
done
