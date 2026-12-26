#!/usr/bin/env bash
# The last four arguments point at completed SET_VALUE, its analysis, DIVISION, and a fresh directory.
set -euo pipefail
umask 077
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONHASHSEED=0
compiler=$1
bf=$2
repeat=$3
analysis=$4
division=$5
out=$6
mkdir "$out"
bash return_build.sh "$compiler" "$out/hia"
cmp "$out/hia/manifest.json" return_kernel.json
python3 -B -S return_native.py "$out/hia" | cmp - return_native.json
python3 -B return_fit.py "$bf" "$repeat/A" "$repeat/kernel" "$out/fit" | cmp - return_fit.json
python3 -B return_predict.py "$out/fit" "$repeat" "$division" "$out/hia" "$out/trace" | cmp - return_predict.json
python3 -B return_score.py "$out/trace" "$analysis" "$out/rows" | cmp - return_score.json
cmp "$out/rows" return_rows.json
python3 -B -S return_cost.py | cmp - return_cost.json
