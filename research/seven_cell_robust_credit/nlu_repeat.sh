#!/usr/bin/env bash
# Usage: bash nlu_repeat.sh COMPILER STACK32 TRACE_DIRECTORY POLYAI_REPOSITORY NEW_DIRECTORY
set -euo pipefail
umask 077
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONHASHSEED=0;
COMPILER=$(realpath -e "$1")
STACK=$(realpath -e "$2")
ROOT=$(realpath -e "$3")
POLY=$(realpath -e "$4")
mkdir -- "$5"
W=$(realpath -e "$5")
cd -- "$(dirname -- "$0")"
verify_stage() {
    local name=$1
    shift
    python3 -B "$@" > "$W/$name.json"
    cmp "$name.json" "$W/$name.json"
    echo "$name matched"
}
python3 -B - "$COMPILER" "$W/guard" <<'PY'
from pathlib import Path
import sys
from artifact_set import build_pinned
name="nlu_cells"
build_pinned(Path(sys.argv[1]),Path(sys.argv[2]),{name:name},{"nlu_allowed":3},
             {name:"5e0f1ba948de7825583b167e5ae130d618efc8d931701c7fb45286244bcb5dd6"})
PY
cmp "$W/guard/manifest.json" nlu_kernel.json
verify_stage nlu_boundary -S nlu_boundary.py "$W/guard"
for p in fit a b c; do
    for d in banking hotels; do
        prefix="nlu_${d}_${p}"
        verify_stage "${prefix}_input" -S nlu_source.py "$POLY" "$d" "$p" "$W/${d}_${p}"
        if [[ "$p" == a ]]; then
            verify_stage "$prefix" nlu_fit.py "$STACK" "$W" "$d" "$W/${d}_model"
        elif [[ "$p" != fit ]]; then
            extra=()
            if [[ "$p" == c ]]; then
                case "$d" in
                    banking) lock=ecbbac447ec3d70bb8c84d04ba3c1e0deb2801780b7a743fdf856057f3484e58 ;;
                    hotels) lock=ed67abc403aa16a549df66fcee3c48fdff94c4250010c1b8e9a13f35793fa283 ;;
                esac
                extra=("$W/nlu_${d}_b.json" "$lock")
            fi
            verify_stage "${prefix}_orders" nlu_issue.py "$STACK" "$W/guard" "$W" "$ROOT/heads" "$d" "$p" "$W/$prefix.bin" "${extra[@]}"
        fi
    done
    if [[ "$p" == b || "$p" == c ]]; then
        for d in banking hotels; do
            prefix="nlu_${d}_${p}"
            verify_stage "$prefix" -S nlu_score.py "$W" "$d" "$p" "$W/${prefix}_orders.json" "$W/$prefix.bin"
        done
    fi
done
verify_stage nlu_audit -S nlu_audit.py "$POLY" "$W"
