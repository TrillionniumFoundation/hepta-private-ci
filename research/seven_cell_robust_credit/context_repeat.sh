#!/usr/bin/env bash
# Use the same upstream BFCL checkout, pinned compiler and an empty new private directory.
set -euo pipefail
umask 077
compiler=$1
bf=$2
work=$3
mkdir "$work"
export PYTHONHASHSEED=0 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
bash gepa_build.sh "$compiler" "$work/gepa"
bash context_build.sh "$compiler" "$work/route"
for phase in A B
do
    python3 -B -S repair_cases.py "$bf" "$phase" "$work/$phase.json" | cmp - "repair_input_$phase.json"
done
python3 -B context_fit.py "$work" "$work/route" "$work/gepa" | cmp - context_fit.json
python3 -B -S context_cases.py "$bf" "$work/questions" | cmp - context_inputs.json
python3 -B context_predict.py "$work/route" "$work/questions" "$work/outs" | cmp - context_predict.json
python3 -B -S repair_cases.py "$bf" C "$work/C.json" | cmp - repair_input_C.json
python3 -B context_score.py "$bf" "$work/questions" "$work/outs" "$work" "$work/route" | cmp - context_score.json
