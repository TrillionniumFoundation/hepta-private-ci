#!/usr/bin/env bash
# Execute from this directory with absolute paths and a new working directory.
set -eu -o pipefail
nab=$1
stack=$2
credit=$3
station=$4
traffic=$5
branch=$6
pending=$7
overlap=$8
work=$9
mkdir -m 700 "$work"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONHASHSEED=0
for name in warm known; do
    group=realTraffic
    if test "$name" = known; then group=realKnownCause; fi
    folder="$work/$name"
    python3 -B cause_value.py "$group" "$nab" "$folder-bits" > "$folder-tasks.json"
    cmp "$folder-tasks.json" "cause_inputs_$name.json"
    python3 -B cause_sources.py "$group" "$nab" "$folder" "$stack" "$credit" \
        "$station/kernel" "$traffic/kernel" "$station/train" "$branch/kernel" "$pending/kernel" \
        > "$folder.json"
    cmp "$folder.json" "cause_stream_$name.json"
    python3 -B cause_audit.py "$group" "$nab" "$station/train" "$folder" "$folder.json" \
        "$branch/kernel" "$overlap/kernel" | cmp - "cause_audit_$name.json"
    printf '%s verified\n' "$name"
done
# Supply CRATE and HIA together for a live Agentd rerun in a purpose-built test copy.
if test -n "${CRATE:-}" || test -n "${HIA:-}"; then
    test -n "$CRATE" && test -n "$HIA"
    python3 -B -S withheld_more.py "$CRATE/hepta-agentd/tests"
fi
bits="$work/known-bits"
for k in 0 1 2 3; do
    if test -n "${CRATE:-}"; then
        python3 -B -S withheld_supervise.py "$CRATE" "$HIA" "$bits/outcomes$k.json" "$bits/agentd$k.json"
        cmp "$bits/agentd$k.json" "cause_agentd$k.json"
    else
        cp "cause_agentd$k.json" "$bits/agentd$k.json"
    fi
done
python3 -B cause_value.py judge "$nab" "$work/known-tasks.json" "$bits" | cmp - cause_value_known.json
