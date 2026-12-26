#!/usr/bin/env bash
# Requires an existing successful tele_repeat.sh directory.
set -euo pipefail
umask 077
compiler=$1
tau=$2
previous=$3
new=$4
mkdir "$new"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONHASHSEED=0
bash slot_build.sh "$compiler" "$new/image"
python3 -B -S slot_model.py "$new/image" | cmp - slot_check.json
for env in original cycles shuffle
do
    python3 -B slot_run.py "$tau" "$previous/compiled" "$new/image" "$previous" "$env" | cmp - "slot_$env.json"
    python3 -B -S slot_law.py "$env" | cmp - "slot_law_$env.json"
done
python3 -B -S slot_verify.py "$new/job.py"
python3 -B slot_verify.py "$new/job.py" local | cmp - slot_verified.json
if [[ -n ${5:-} ]]; then
    python3 -B -S slot_verify.py "$new/job.py" "$5" | cmp - slot_verified.json
fi
