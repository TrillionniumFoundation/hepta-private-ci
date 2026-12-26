#!/usr/bin/env bash
# A pinned Hepta compiler, upstream tau2 checkout, fresh work directory and worker count.
set -euo pipefail
umask 077
compiler=$1
tau=$2
work=$3
workers=${4:-3}
mkdir "$work"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONHASHSEED=0
bash tele_build.sh "$compiler" "$work/compiled"
python3 -B tele_read.py "$tau" | cmp - tele_read.json
python3 -B tele_source.py "$tau" "$work/source"
python3 -B tele_policy.py "$tau" "$work/compiled" | cmp - tele_checks.json
python3 -B tele_fit.py "$tau" "$work/compiled" | cmp - tele_A.json
for p in dev B C
do
    base="$work/$p"
    python3 -B tele_driver.py extract "$tau" "$p" "$base.cases" | cmp - "tele_input_$p.json"
    python3 -B tele_driver.py predict "$work/source" "$work/compiled" "$p" "$base.cases" \
        "$base.log" "$workers" | cmp - "tele_run_$p.json"
    python3 -B tele_score.py "$tau" "$p" "$base.log" | cmp - "tele_$p.json"
done
