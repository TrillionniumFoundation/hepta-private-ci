#!/usr/bin/env bash
# Usage: bash mixed_repeat.sh COMPILER STACK32 TRACE_DIRECTORY AGIF_REPOSITORY NEW_DIRECTORY
# The first run used the official train/dev/test partitions in that order.
# This replay reads no Git objects other than those already present.
set -euo pipefail
umask 077
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONHASHSEED=0
COMPILER=$(realpath -e "$1")
STACK=$(realpath -e "$2")
ROOT=$(realpath -e "$3")
AGIF=$(realpath -e "$4")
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
name="mixed_cells"
build_pinned(Path(sys.argv[1]),Path(sys.argv[2]),{name:name},{"set_wide":3},
             {name:"2f16cd850229ce25cd1f3da4c4c02592666fe4709171022545a9532741bacbb8"})
PY
cmp "$W/guard/manifest.json" mixed_kernel.json
for d in MixATIS MixSNIPS; do
    k="mixed_$d"
    src="$W/$d"
    mkdir -- "$src"
    verify_stage "${k}_train" mixed_source.py "$AGIF" "$d" train "$src/train"
    verify_stage "${k}_a" mixed_fit.py "$STACK" "$d" "$src/train" "$src/fit"
    issue=(mixed_head.py "$STACK" "$W/guard" "$d")
    model=("$src/fit" "$ROOT/heads")
    verify_stage "${k}_dev" mixed_source.py "$AGIF" "$d" dev "$src/dev"
    verify_stage "${k}_b_orders" "${issue[@]}" B "${model[@]}" "$src/dev/free" "$src/B.bin"
    verify_stage "${k}_b" -S mixed_score.py "$d" B "$src/train" "$src/dev" "$W/${k}_b_orders.json" "$src/B.bin"
    case "$d" in
        MixATIS) lock=e0f03a782c8329e009f572f76a8fe496cece99c7199038719c0ecb666c4c1ccf ;;
        MixSNIPS) lock=836fb4ad1257658363dfd6e6a18d520fd394ca76d6687379959a2506d32e9a60 ;;
    esac
    verify_stage "${k}_test" mixed_source.py "$AGIF" "$d" test "$src/test"
    verify_stage "${k}_c_orders" "${issue[@]}" C "${model[@]}" "$src/test/free" "$src/C.bin" "$W/${k}_b.json" "$lock"
    verify_stage "${k}_c" -S mixed_score.py "$d" C "$src/train" "$src/test" "$W/${k}_c_orders.json" "$src/C.bin" "$src/dev"
done
verify_stage mixed_proof -S mixed_proof.py "$W/guard"
verify_stage mixed_audit -S mixed_audit.py "$AGIF" "$W"
