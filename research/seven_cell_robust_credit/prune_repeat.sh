#!/usr/bin/env bash
# Provide a fresh workspace after transfer_repeat.sh and overlap_repeat.sh.
set -euo pipefail
compiler=$1
nab=$2
orders=$3
overlap=$4
work=$5
mkdir -m 700 "$work"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONHASHSEED=0
python3 -B - "$compiler" "$work/kernel" <<'PY'
from pathlib import Path
import sys
from artifact_set import build_pinned
name="prune_cells"
build_pinned(Path(sys.argv[1]),Path(sys.argv[2]),{name:name},{"prune_merge":6,"prune_robust":2},
             {name:"ed9b1b654f32cfa00af6fe7347d7b2b0052f33cf2127124b08c03856032b7fb2"})
PY
cmp "$work/kernel/manifest.json" prune_kernel.json
python3 -B prune_checks.py "$work/kernel" "$overlap/kernel" | cmp - prune_checks.json
g++ -std=c++20 -Wall -Wextra -O3 -o "$work/scan" prune_scan.cpp "$work/kernel/prune_cells.so"
"$work/scan" 2>"$work/counts" | sha256sum >"$work/sum"
python3 -B -S - "$work" <<'PY'
import json,sys
from pathlib import Path
p = Path(sys.argv[1])
rows = [list(map(int,s.split())) for s in (p/"counts").read_text().splitlines()]
report = dict(tables=6545,cases=sum(z[2] for z in rows),digest=(p/"sum").read_text().split()[0],rows=rows)
if len(rows)!=12 or report!=json.loads(Path("prune_native.json").read_bytes()):
    raise ValueError("64-bit scan")
device = json.loads(Path("prune_gpu.json").read_bytes())
if "T4" not in device.pop("device") or report!=device:
    raise ValueError("device report")
PY
for group in realTraffic realAdExchange realAWSCloudwatch realTweets; do
    python3 -B prune_study.py "$group" "$nab" "$orders/$group" "$work/kernel" "$overlap/kernel" \
        | cmp - "prune_$group.json"
    printf '%s verified\n' "$group"
done
