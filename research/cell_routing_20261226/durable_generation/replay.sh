#!/usr/bin/env bash
set -euo pipefail
umask 077
HERE=$(cd "$(dirname "$0")" && pwd)
mkdir -m700 inputs
cp "$HERE"/{durable_trial.py,durable_review.py,DURABLE_PLAN.md} inputs/
cp "$HERE"/../{carry_host.py,shared_tokens.py} inputs/
ln -s "$HERE/../../ndu_portfolio_continuation_20261229/natural_inputs/durable_state_v1" inputs/durable_state_v1
REFERENCE="$HERE/actual.json"
HERE="$PWD/inputs"
export PYTHONPATH="$HERE:$SRC"
PY=${PY:-python3}
test ! -e work
test ! -e actual.json
cd_before=$PWD
mkdir -m700 work
run_durable_phase(){
 local phase="$1" expect="$2" code=0
 "$PY" -B "$HERE/durable_trial.py" "$phase" "$SRC" "$BASEDIR" "$ELF" work || code=$?
 echo "$phase $code"
 test "$code" = "$expect"
 printf '%s %s\n' "$phase" "$code" >> work/exits.txt
}
run_durable_phase reference 0
run_durable_phase cut 43
run_durable_phase resume 0
run_durable_phase rollback-plain 41
run_durable_phase rollback-alternate 41
run_durable_phase failure-review 0
wc -c work/*.json
sha256sum work/*.json
"$PY" -BS "$HERE/durable_review.py" work > actual.json
"$PY" -BS "$HERE/durable_review.py" actual.json
cmp "$REFERENCE" "$cd_before/actual.json"
