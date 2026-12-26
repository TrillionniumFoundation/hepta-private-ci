#!/usr/bin/env bash
# Run in the laboratory after station_repeat.sh. Inputs are absolute paths.
set -euo pipefail
ett=$1
nab=$2
stack=$3
compiler=$4
credit=$5
station=$6
work=$7
mkdir -m 700 "$work"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONHASHSEED=0
python3 -B - "$compiler" "$work/kernel" <<'PY'
from pathlib import Path
import sys
from artifact_set import build_pinned
name = "evidence_cells"
build_pinned(Path(sys.argv[1]),Path(sys.argv[2]),{name:name},{"evidence_select":6},
             {name:"6da690a0dd4fa880d8f5fa635c4fc39ca3536cdd0618612dceb0216aaf14a70a"})
PY
cmp "$work/kernel/manifest.json" evidence_kernel.json
for mode in B C; do
    python3 -B evidence_compare.py "$mode" "$ett" "$station/$mode" "$work/kernel" "$station/kernel" | cmp - "evidence_$mode.json"
done
for mode in warm realTraffic realAdExchange; do
    input=$nab
    if test "$mode" = warm; then input=$ett; fi
    python3 -B traffic_stream.py "$mode" "$input" "$work/$mode" "$stack" "$credit" \
        "$station/kernel" "$work/kernel" "$station/train" | cmp - "traffic_stream_$mode.json"
    python3 -B traffic_judge.py "$mode" "$input" "$station/train" "$work/$mode" | cmp - "traffic_judge_$mode.json"
    if test "$mode" = warm; then
        cmp "$work/warm/0" "$work/warm/1"
        cmp "$work/warm/2" "$work/warm/3"
    fi
    printf '%s verified\n' "$mode"
done
python3 -B traffic_explain.py "$nab" "$work" | cmp - traffic_explain.json
