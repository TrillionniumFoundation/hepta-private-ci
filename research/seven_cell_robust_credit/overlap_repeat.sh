#!/usr/bin/env bash
# From this laboratory, after station_repeat.sh and traffic_repeat.sh. Absolute paths.
set -euo pipefail
compiler=$1
nab=$2
station=$3
traffic=$4
work=$5
mkdir -m 700 "$work"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONHASHSEED=0
python3 -B - "$compiler" "$work/kernel" <<'PY'
from pathlib import Path
import sys
from artifact_set import build_pinned
k = "overlap_cells"
build_pinned(Path(sys.argv[1]),Path(sys.argv[2]),{k:k},{"overlap_product":3},
             {k:"091679abb10c21504480ce91b3a955436e69d7db54c10ba63574272282f6a277"})
PY
cmp "$work/kernel/manifest.json" overlap_kernel.json
python3 -B -S overlap_checks.py "$work/kernel" | cmp - overlap_checks.json
python3 -B overlap_archive.py "$nab" "$traffic" "$station/train" "$work/kernel" | cmp - overlap_archive.json
printf 'Checked exact shared-outcome counts, conservative arithmetic and ordered replay.\n'
