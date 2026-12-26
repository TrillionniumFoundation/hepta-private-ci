#!/usr/bin/env bash
# From this research directory. Use the pinned data checkouts and a new private output directory.
set -euo pipefail
umask 077
compiler=$1
tau=$2
bf=$3
upstream=$4
work=$5
mkdir "$work"
export PYTHONHASHSEED=0 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
bash gepa_build.sh "$compiler" "$work/gepa"
bash repair_build.sh "$compiler" "$work/proj"
python3 -B -S repair_native.py "$work/proj" | cmp - repair_check.json
for stage in A B C
do
    old="$work/tau-$stage"
    new="$work/bf-$stage"
    python3 -B -S gepa_cases.py "$tau" "$stage" "$old" | cmp - "gepa_input_$stage.json"
    python3 -B -S repair_cases.py "$bf" "$stage" "$new" | cmp - "repair_input_$stage.json"
    if [[ "$stage" == A ]]; then
        python3 -B -S repair_search.py "$upstream" "$work/gepa" "$work/proj" "$old" "$new" > "$work/models"
        cmp "$work/models" repair_A.json
        python3 -B -S repair_review.py "$old" "$new" "$work/models" | cmp - repair_review.json
    else
        python3 -B -S repair_judge.py "$stage" "$work/gepa" "$old" "$new" | cmp - "repair_$stage.json"
    fi
done
