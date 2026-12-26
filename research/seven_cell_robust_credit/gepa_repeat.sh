#!/usr/bin/env bash
# Arguments are the pinned Hepta toolchain, GEPA git checkout, tau2 git checkout and a fresh directory.
set -euo pipefail
umask 077
compiler=$1
gepa=$2
tau=$3
work=$4
mkdir "$work"
export PYTHONHASHSEED=0
bash gepa_build.sh "$compiler" "$work/image"
python3 -B -S gepa_check.py "$gepa" "$work/image" | cmp - gepa_checks.json
for phase in A B C
do
    data="$work/$phase.json"
    receipt="gepa_input_$phase.json"
    python3 -B -S gepa_cases.py "$tau" "$phase" "$data" | cmp - "$receipt"
    if [[ "$phase" == A ]]
    then
        python3 -B -S gepa_search.py "$gepa" "$work/image" "$data" "$receipt" | cmp - gepa_A.json
    else
        python3 -B -S gepa_judge.py "$phase" "$data" "$work/image" | cmp - "gepa_$phase.json"
    fi
done
