#!/usr/bin/env bash
# Run from the laboratory directory on Linux x86-64. Use absolute paths.
set -euo pipefail
repo=$1
stack=$2
compiler=$3
credit=$4
work=$5
mkdir -m 700 "$work"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONHASHSEED=0
python3 -B - "$compiler" "$work/kernel" <<'PY'
from pathlib import Path
import sys
from artifact_set import build_pinned
k="station_cells"
build_pinned(Path(sys.argv[1]),Path(sys.argv[2]),{k:k},
             {"station_fraction":3,"station_update":4,"station_reserve":4,"station_refund":4},
             {k:"898dc6f305cd35c01f335fd9032e3a856addebe252d70db65a431a00f39b0c7b"})
PY
cmp "$work/kernel/manifest.json" station_kernel.json
python3 -B -S station_checks.py "$work/kernel" | cmp - station_checks.json
python3 -B -S station_risk.py | cmp - station_risk.json
python3 -B station_counterexample.py "$work/kernel" "$credit" | cmp - station_counterexample.json
train="$work/train"
python3 -B -S station_data.py "$repo" "$stack" "$credit" "$train" | cmp - station_data.json
mkdir "$train/fit"
for name in instant recent raw slow dual season wide; do
    python3 -B station_fit.py "$train/A" "$name" "$train/fit/$name" | cmp - "station_fit_$name.json"
done
python3 -B station_validate.py "$stack" "$train" >"$work/B.json"
cmp "$work/B.json" station_validate.json
for stage in perturb B C; do
    python3 -B station_stream.py "$stage" "$repo" "$stack" "$credit" "$work/kernel" "$train" "$work/$stage" | cmp - "station_stream_$stage.json"
    if test "$stage" != perturb; then
        python3 -B station_replay.py "$stage" "$repo" "$train" "$work/$stage" | cmp - "station_replay_$stage.json"
        python3 -B station_seeds.py "$stage" "$repo" "$work/$stage" | cmp - "station_seeds_$stage.json"
    fi
done
cmp "$work/B/issued" "$work/perturb/issued"
python3 -B -S - <<'PY'
import json
from pathlib import Path
cpu, gpu = [json.loads(Path(f"station_{kind}.json").read_bytes()) for kind in ("risk","gpu")]
if cpu["result"]!=gpu["result"] or gpu["device"]!="Tesla T4":
    raise ValueError("device receipt")
print("B and C verified, including retrospective cost checks and the stored T4 result.")
PY
