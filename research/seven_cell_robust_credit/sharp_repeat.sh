#!/usr/bin/env bash
# First rerun set_value_repeat.sh and set_value_surface_repeat.sh.
# Arguments are absolute paths, the last one must be unused.
set -euo pipefail
umask 077
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONHASHSEED=0
compiler=$1
repeat=$2
path=$3
out=$4
mkdir "$out"
bash sharp_build.sh "$compiler" "$out/hia"
python3 -B -S sharp_check.py "$out/hia" | cmp - sharp_check.json
python3 -B sharp_observe.py "$repeat" "$path" "$out/tape" | cmp - sharp_observe.json
python3 -B -S sharp_audit.py "$out/hia" "$out/tape" "$out/fees" | cmp - sharp_audit.json
python3 -B -S sharp_plan.py "$out/tape" "$out/fees" "$out/orders" | cmp - sharp_plan.json
python3 -B sharp_verify.py "$out/tape" "$out/fees" "$out/orders" "$path" | cmp - sharp_verify.json
