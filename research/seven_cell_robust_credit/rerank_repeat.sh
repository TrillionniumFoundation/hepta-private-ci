#!/usr/bin/env bash
# Usage: bash rerank_repeat.sh STACK32 COMPLETE_MIXED_REPLAY NEW_DIRECTORY
set -euo pipefail
umask 077
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONHASHSEED=0
STACK=$(realpath -e "$1")
ROOT=$(realpath -e "$2")
mkdir -- "$3"
W=$(realpath -e "$3")
cd -- "$(dirname -- "$0")"
verify_stage() {
    local name=$1
    shift
    python3 -B "$@" > "$W/$name.json"
    cmp "$name.json" "$W/$name.json"
    echo "$name matched"
}
verify_stage mixed_frontier -S mixed_frontier.py "$ROOT"
for d in MixATIS MixSNIPS; do
    verify_stage "rerank_${d}_a" rerank_fit.py "$STACK" "$ROOT/guard" "$ROOT" "$d" "$W/$d"
    verify_stage "rerank_${d}" rerank_eval.py "$STACK" "$ROOT/guard" "$d" "$ROOT" "$W/$d" "$W/${d}_answers"
done
verify_stage rerank_support rerank_support.py "$ROOT"
