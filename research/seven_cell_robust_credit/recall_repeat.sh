#!/usr/bin/env bash
set -euo pipefail
umask 077
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONHASHSEED=0
compiler=$1
credit=$2
duty=$3
feed=$4
out=$5
mkdir "$out"
bash recall_build.sh "$compiler" "$out/kernel"
python3 -B -S recall_test.py "$out/kernel" | cmp - recall_test.json
python3 -B -S recall_live.py "$credit" "$duty" "$out/kernel" "$feed" "$out/log" | cmp - recall_live.json
python3 -B -S recall_check.py "$feed" "$out/log" "$out/rows" | cmp - recall_check.json
cmp "$out/rows" recall_rows.json
