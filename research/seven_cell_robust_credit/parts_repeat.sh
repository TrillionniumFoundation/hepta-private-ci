#!/usr/bin/env bash
# Usage: bash parts_repeat.sh COMPILER COMPLETE_MIXED_REPLAY NEW_DIRECTORY
set -euo pipefail
umask 077
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONHASHSEED=0
COMPILER=$(realpath -e "$1")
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
python3 -B - "$COMPILER" "$W/guard" <<'PY'
from pathlib import Path
import sys
from artifact_set import build_pinned
name="parts_cells"
build_pinned(Path(sys.argv[1]),Path(sys.argv[2]),{name:name},{"part_credit":6},
             {name:"eabf3ad8067d04c15d1b5686dd83c24a6c02a27fab4fa7a1f318cdb5a93c3f52"})
PY
cmp "$W/guard/manifest.json" parts_kernel.json
verify_stage parts_boundary parts_boundary.py "$W/guard"
for d in MixATIS MixSNIPS; do
    verify_stage "parts_${d}" parts.py "$W/guard" "$ROOT/guard" "$d" "$ROOT" "$W/$d"
done
