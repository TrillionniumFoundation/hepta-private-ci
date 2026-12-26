#!/usr/bin/env bash
set -euo pipefail
umask 077
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONHASHSEED=0
compiler=$1
repeat=$2
analysis=$3
out=$4
mkdir "$out"
bash division_build.sh "$compiler" "$out/hia"
python3 -B -S division_wide.py "$out/hia" | cmp - division_wide.json
python3 -B division_fit.py "$repeat/A" "$out/fit" | cmp - division_fit.json
python3 -B division_predict.py "$out/fit" "$repeat" "$out/hia" "$out/trace" | cmp - division_predict.json
python3 -B division_score.py "$out/trace" "$analysis" "$out/rows" | cmp - division_score.json
cmp "$out/rows" division_rows.json
