#!/usr/bin/env bash
# Rebuild and compare every recorded file. Pass absolute paths. The target must be absent.
set -euo pipefail
repo=$1
stack=$2
compiler=$3
work=$4
mkdir -m 700 "$work"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONHASHSEED=0
python3 -B - "$compiler" "$work/kernel" <<'PY'
from pathlib import Path
import sys
from artifact_set import build_pinned
k="year_cells"
build_pinned(Path(sys.argv[1]),Path(sys.argv[2]),{k:k},{"year_credit":3},
             {k:"375b7bbc087df152f0d4573c4feff00245358ba3e9959c424336491eebbe075d"})
PY
cmp "$work/kernel/manifest.json" year_kernel.json
a="$work/train"
python3 -B -S year_data.py "$repo" "$stack" "$work/kernel" "$a" | cmp - year_data.json
python3 -B -S year_clock.py "$a" | cmp - year_clock.json
mkdir "$a/fit"
for arm in instant recent raw slow dual wide; do
    python3 -B year_fit.py "$a/A" "$arm" "$a/fit/$arm" | cmp - "year_fit_$arm.json"
done
python3 -B year_validate.py "$stack" "$a" "$a/actions" | cmp - year_validate.json
ticket=e49e3765f3422c44e79b438cf212fe7f738a78c1c8e5f88c70313b5e16762865
for split in synthetic perturb test; do
    python3 -B year_score.py "$split" "$repo" "$stack" "$work/kernel" "$a" "$work/$split" "$ticket" | cmp - "year_$split.json"
done
python3 -B year_replay.py "$repo" "$work/kernel" "$a" "$work/test" | cmp - year_replay.json
python3 -B year_audit.py "$a" "$work/test" | cmp - year_audit.json
python3 -B -S year_export.py "$a" "$work/export" | cmp - year_export.json
python3 -B -S year_host_check.py "$work/test" ../../codex-rs/hepta-agentd/src/automation_effect_host.rs
