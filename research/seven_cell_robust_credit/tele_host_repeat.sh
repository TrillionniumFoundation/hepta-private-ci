#!/usr/bin/env bash
# From this directory. Use a fresh disposable codex-rs copy. All paths absolute.
set -euo pipefail
umask 077
crate=$1
hia=$2
tau=$3
tele=$4
work=$5
test -x "${HEPTA_COGNITIVE_TEST_CODEX_EXE:?build the CLI first}"
mkdir "$work"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONHASHSEED=0
python3 -B tele_tapes.py "$tau" "$work/tape.json" | cmp - tele_tapes.json
python3 -B -S tele_live_check.py "$tele" "$work/tape.json" | cmp - tele_live_check.json
python3 -B -S priced_bind.py "$crate/hepta-agentd/tests"
python3 -B -S tele_live.py "$crate" "$hia" "$tele" "$work/tape.json" "$work/signed.json" 48
cmp "$work/signed.json" tele_signed.json
python3 -B tele_actual.py "$tau" "$tele" "$work/signed.json" | cmp - tele_actual.json
python3 -B -S tele_outcomes.py tele_actual.json | cmp - tele_outcomes.json
