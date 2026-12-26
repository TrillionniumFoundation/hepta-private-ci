#!/usr/bin/env bash
# Usage: bash label_repeat.sh COMPILER NLU_DIRECTORY NEW_DIRECTORY
set -euo pipefail
umask 077
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONHASHSEED=0;
COMPILER=$(realpath -e "$1")
NLU=$(realpath -e "$2")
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
python3 -B - "$COMPILER" "$W/guard" <<'PY'
from pathlib import Path
import sys
from artifact_set import build_pinned
name="label_cells"
build_pinned(Path(sys.argv[1]),Path(sys.argv[2]),{name:name},{"label_rank":3},
             {name:"6bb52e28920067083758cb7c4a8618a6f585eb961fe0aeded88c7322d26d9da8"})
PY
cmp "$W/guard/manifest.json" label_kernel.json
for d in banking hotels; do
    verify_stage "label_${d}_fit" label_fit.py "$NLU" "$d" "$W/$d"
done
for step in b c; do
    for d in banking hotels; do
        id="label_${d}_${step}"
        verify_stage "${id}_orders" -S label_issue.py "$W/guard" "$NLU/guard" "$NLU" "$W/$d" "$d" "$step" "$W/$id.bin"
        verify_stage "$id" -S label_score.py "$NLU" "$d" "$step" "$W/${id}_orders.json" "$W/$id.bin"
    done
done
