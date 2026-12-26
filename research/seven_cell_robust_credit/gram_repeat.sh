#!/usr/bin/env bash
# After SET_VALUE.md and set_value_surface_repeat.sh. Keep R sealed.
set -euo pipefail
umask 077
repeat=$1
analysis=$2
out=$3
mkdir "$out"
export OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONHASHSEED=0
python3 -B gram_train.py "$repeat/A" "$out/models" | cmp - gram_train.json
python3 -B gram_forecast.py "$repeat" "$out/models" "$out/actions" | cmp - gram_forecast.json
python3 -B gram_score.py "$out/actions" "$analysis" "$out/rows" | cmp - gram_score.json
cmp "$out/rows" gram_rows.json
