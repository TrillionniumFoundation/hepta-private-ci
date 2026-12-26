#!/usr/bin/env bash
# First reproduce set_value_repeat.sh to create $2, then use a new directory $3.
set -euo pipefail
umask 077
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONHASHSEED=0
bf=$1
repeat=$2
out=$3
python3 -B set_value_surface_check.py | cmp - set_value_surface_check.json
python3 -B set_value_path.py "$bf" "$repeat" "$out" | cmp - set_value_path.json
for phase in B C S
do
    python3 -B set_value_surface.py "$out" "$phase" | cmp - "set_value_surface_$phase.json"
done
python3 -B set_value_joint.py "$out" | cmp - set_value_joint.json
