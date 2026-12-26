#!/usr/bin/env bash
# Linux x86-64. Use a fresh disposable codex-rs copy with an already built CLI.
set -euo pipefail
umask 077
crate=$1
pkg=$2
image=$3
folder=$4
out=$5
test -x "${HEPTA_COGNITIVE_TEST_CODEX_EXE:?build the Codex CLI first}"
mkdir "$out"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONHASHSEED=0
python3 -B -S priced_bind.py "$crate/hepta-agentd/tests"
python3 -B -S sharp_live.py "$crate" "$pkg" "$image" "$folder" "$out/formal" 48
cmp "$out/formal/receipts" sharp_host_trace.json
python3 -B -S sharp_review_check.py "$folder" "$out/formal/receipts" "$out/rows" | cmp - sharp_host.json
cmp "$out/rows" sharp_host_rows.json
python3 -B -S sharp_denied.py "$crate" "$pkg" "$image" "$folder" | cmp - sharp_denied.json
