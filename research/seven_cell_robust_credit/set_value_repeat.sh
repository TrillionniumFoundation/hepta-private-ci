#!/usr/bin/env bash
# Run in this directory with the fixed Python packages and the two upstream trees.
set -euo pipefail
umask 077
compiler=$1
bf=$2
out=$3
mkdir "$out"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONHASHSEED=0
bash context_repeat.sh "$compiler" "$bf" "$out/previous"
bash set_value_build.sh "$compiler" "$out/kernel"
python3 -B -S set_value_check.py | cmp - set_value_check.json
python3 -B set_value_native.py "$out/kernel" | cmp - set_value_native.json
python3 -B set_value_fold.py "$bf" "$out/previous/questions" | cmp - set_value_fold.json
python3 -B set_value_cases.py "$bf" A "$out/A" | cmp - set_value_input_A.json
python3 -B set_value_fit.py "$out/A" "$out/model" | cmp - set_value_fit.json
for phase in B C S
do
    python3 -B set_value_cases.py "$bf" "$phase" "$out/$phase" | cmp - "set_value_input_$phase.json"
    python3 -B set_value_predict.py "$phase" "$out/$phase" "$out/model" "$out/kernel" \
        "$out/previous/route" "$out/$phase.out" | cmp - "set_value_forecast_$phase.json"
    python3 -B set_value_score.py "$bf" "$phase" "$out/$phase.out" "$out/kernel" | cmp - "set_value_$phase.json"
done
