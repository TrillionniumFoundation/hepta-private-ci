#!/usr/bin/env bash
# Run from this directory with a clean test copy, HIA package, NAB object store, and fresh directory.
set -euo pipefail
crate=$1
hia=$2
nab=$3
work=$4
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONHASHSEED=0
python3 -B -S priced_cases.py "$work"
python3 -B -S priced_bind.py "$crate/hepta-agentd/tests"
for key in steps equal large_loss large_gain boundary known; do
    dest="$key"
    if test "$key" = steps; then dest=smoke; fi
    python3 -B -S priced_supervise.py "$crate" "$hia" "$work/$key.json" "$work/$key-out.json"
    cmp "$work/$key-out.json" "priced_$dest.json"
done
python3 -B -S priced_audit.py | cmp - priced_audit.json
python3 -B priced_transfer.py "$nab" | cmp - priced_transfer.json
