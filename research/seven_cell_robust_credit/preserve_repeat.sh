#!/usr/bin/env bash
# Reuse a completed trace_repeat.sh directory. Write new evidence to a separate directory.
# Usage: bash preserve_repeat.sh COMPILER STACK32 TRACE_DIRECTORY NEW_DIRECTORY
set -euo pipefail
umask 077
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONHASHSEED=0
COMPILER=$(realpath -e "$1")
STACK=$(realpath -e "$2")
ROOT=$(realpath -e "$3")
mkdir -- "$4"
W=$(realpath -e "$4")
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
name="preserve_cells"
build_pinned(Path(sys.argv[1]),Path(sys.argv[2]),{name:name},{"set_allowed":3},
             {name:"8fd8bcd7aaa9f9ff1ab47bf1974e057ce85530601842d82e532abd0712024653"})
PY
cmp "$W/guard/manifest.json" preserve_kernel.json
verify_stage preserve_proof -S preserve_proof.py "$W/guard"
issue=(preserve_issue.py "$STACK" "$W/guard")
model=("$ROOT/fit" "$ROOT/heads")
verify_stage preserve_b_orders "${issue[@]}" B "${model[@]}" "$ROOT/dev/free" "$ROOT/bo" "$W/alt_b"
verify_stage preserve_b -S preserve_score.py "$ROOT/dev/judge" "$W/alt_b" "$W/preserve_b_orders.json"
verify_stage preserve_c_orders "${issue[@]}" C "${model[@]}" "$ROOT/test/free" "$ROOT/co" "$W/alt_c" \
    "$W/preserve_b.json" 503e7ff471d14f3924730cfc57ed4a7094d4b63ae0c2906d766476e7963b3ccf
verify_stage preserve_c -S preserve_score.py "$ROOT/test/judge" "$W/alt_c" "$W/preserve_c_orders.json"
