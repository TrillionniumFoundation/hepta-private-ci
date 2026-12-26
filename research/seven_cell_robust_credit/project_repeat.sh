#!/usr/bin/env bash
# Supply three pinned checkouts, a completed gepa_repeat work tree and a new directory.
set -euo pipefail
umask 077
compiler=$1
gepa=$2
tau=$3
prior=$4
work=$5
mkdir "$work"
export PYTHONHASHSEED=0 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
bash project_build.sh "$compiler" "$work/project"
python3 -B -S project_check.py "$gepa" "$work/project" "$prior/A.json" | cmp - project_check.json
for phase in A B C
do
    data="$work/$phase.json"
    python3 -B -S project_cases.py "$tau" "$phase" "$data" | cmp - "project_input_$phase.json"
    if [[ "$phase" == A ]]
    then
        python3 -B -S project_fit.py "$gepa" "$work/project" "$data" | cmp - project_A.json
    else
        python3 -B -S project_judge.py "$phase" "$data" "$prior/image" | cmp - "project_$phase.json"
    fi
done
