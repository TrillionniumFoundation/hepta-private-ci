#!/usr/bin/env bash
# Reproduce the external transfer and its subsequent, explicitly exploratory output heads.
# Usage: bash trace_repeat.sh MULTIWOZ_REPO STACK32 NEW_DIRECTORY
set -euo pipefail
umask 077
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONHASHSEED=0
MW=$(realpath -e "$1")
IMAGE=$(realpath -e "$2")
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
verify_stage trace_train trace_source.py "$MW" train "$W/train"
verify_stage trace_readout trace_text.py "$W/train" "$W/fit"
verify_stage trace_a trace_fit.py "$IMAGE" "$W/train" "$W/fit" "$W/prior"
execute=(trace_run.py execute "$IMAGE" "$W/fit" "$W/prior")
verify_stage trace_dev trace_source.py "$MW" dev "$W/dev"
verify_stage trace_b_orders "${execute[@]}" "$W/dev/free" "$W/dev/memory" "$W/bo"
verify_stage trace_b -S trace_judge.py "$W/dev" "$W/bo" "$W/trace_b_orders.json" B
verify_stage trace_test trace_source.py "$MW" test "$W/test"
verify_stage trace_c_orders "${execute[@]}" "$W/test/free" "$W/test/memory" "$W/co" \
    "$W/trace_b.json" a1140986e009511e986378a554a094ac26d3b43e085fa6608195b44133d705df
verify_stage trace_c -S trace_judge.py "$W/test" "$W/co" "$W/trace_c_orders.json" C
verify_stage trace_rank trace_rank.py "$W/fit" "$W/dev" "$W/bo" "$W/test" "$W/co" "$W/distribution"
verify_stage trace_boot trace_boot.py "$W/distribution" "$W/paired.py"
verify_stage count_fit count_fit.py "$W/train" "$W/fit" "$W/heads"
verify_stage count_b_orders count_issue.py "$IMAGE" B "$W/fit" "$W/heads" "$W/dev/free" "$W/bo" "$W/out_b"
verify_stage count_b -S count_score.py "$W/dev/judge" "$W/out_b" "$W/count_b_orders.json"
verify_stage count_c_orders count_issue.py "$IMAGE" C "$W/fit" "$W/heads" "$W/test/free" "$W/co" "$W/out_c" \
    "$W/count_b.json" 8a47562882337b6d7e08c2b3f0012e4e6b538de88497b2cf5e466d08cf8a433e
verify_stage count_c -S count_score.py "$W/test/judge" "$W/out_c" "$W/count_c_orders.json"
