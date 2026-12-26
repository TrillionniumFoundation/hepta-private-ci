#!/usr/bin/env bash
# Usage: bash dialogue_repeat.sh SGD_GIT_DIR HEPTA_CHECKOUT NEW_ABSOLUTE_DIRECTORY
set -euo pipefail
umask 077
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONHASHSEED=0
SGD=$(realpath -e "$1")
COMPILER=$(realpath -e "$2")
mkdir -- "$3"
W=$(realpath -e "$3")
cd -- "$(dirname -- "$0")"
python3 -B - "$COMPILER" "$W/image" <<'PY'
from artifact_set import build_pinned
from pathlib import Path
import json,sys
q=json.loads(Path('dialogue_kernel.json').read_bytes())
name="dialogue_cells"
build_pinned(Path(sys.argv[1]),Path(sys.argv[2]),{name:name},q["arguments_u64"],{name:q["artifacts"][name]["elf"]})
PY
cmp dialogue_kernel.json "$W/image/manifest.json"
repeat_stage() {
    local report=$1
    shift
    python3 -B "$@" > "$W/$report.json"
    cmp "dialogue_$report.json" "$W/$report.json"
    echo "$report matched"
}
repeat_stage native dialogue_native.py "$W/image"
repeat_stage train dialogue_source.py "$SGD" train "$W/train"
repeat_stage readout dialogue_text.py "$W/train" "$W/fit"
repeat_stage a dialogue_credit.py "$W/image" "$W/train" "$W/fit" "$W/prior"
repeat_stage weights dialogue_weights.py "$W/prior" "$W/folds.py"
repeat_stage dense dialogue_dense.py "$W/prior/shards.bin"
repeat_stage dev dialogue_source.py "$SGD" dev "$W/dev"
execute=(dialogue_execute.py "$W/image" "$W/fit" "$W/prior")
repeat_stage b_orders "${execute[@]}" "$W/dev/free" "$W/dev/memory" "$W/bo"
repeat_stage b dialogue_score.py "$W/dev" "$W/bo" "$W/b_orders.json" B
repeat_stage test dialogue_source.py "$SGD" test "$W/test"
repeat_stage c_orders "${execute[@]}" "$W/test/free" "$W/test/memory" "$W/co" \
    "$W/b.json" 30552af51bc81b18dadee57aa6f8393561932382f249e75d72a02896651dc113
repeat_stage c dialogue_score.py "$W/test" "$W/co" "$W/c_orders.json" C
python3 -B -S dialogue_limits.py "$SGD" "$W/co" > "$W/limits.json"
cmp dialogue_limits.json "$W/limits.json"
echo 'Independent aggregate and limits matched'
