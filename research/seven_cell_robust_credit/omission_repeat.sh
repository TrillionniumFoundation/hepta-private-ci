#!/usr/bin/env bash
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
python3 -B omission_fit.py "$bf" "$repeat/A" "$out/models" | cmp - omission_fit.json
python3 -B omission_predict.py "$out/models" "$repeat" "$division/hia" "$out/pred" | cmp - omission_predict.json
python3 -B omission_score.py "$out/pred" "$analysis" "$out/rows" | cmp - omission_score.json
cmp "$out/rows" omission_rows.json
bash integer_build.sh "$compiler" "$out/integer"
cmp "$out/integer/manifest.json" integer_kernel.json
python3 -B -S integer_native.py "$out/integer" | cmp - integer_native.json
python3 -B integer_audit.py "$out/models" "$repeat" "$out/pred" "$division/hia" "$out/integer" "$out/amended" | cmp - integer_audit.json
python3 -B integer_score.py "$out/pred" "$out/amended" "$analysis" | cmp - integer_score.json
