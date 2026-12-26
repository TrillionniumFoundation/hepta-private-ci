#!/usr/bin/env bash
# From this directory, supply the pinned compiler and a new, absolute work path.
set -euo pipefail
compiler=$1
d=$2
mkdir -m 700 "$d"
work="$d/kernel"
kernel=$work
set -euo pipefail;export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python3 -B - "$compiler" "$work" <<'PY'
from pathlib import Path
import sys
from artifact_set import build_pinned
name="option_cells"
build_pinned(Path(sys.argv[1]),Path(sys.argv[2]),{name:name},
             {"option_propose":5,"option_apply":3,"option_backup":5},
             {name:"8780534dd2f83cb8ad584d93d98aab232a4521057d7921a1029ea9ee97001f99"})
PY
cmp "$work/manifest.json" option_kernel.json
python3 -B -S option_verify.py "$kernel" | cmp - option_verify.json
set -euo pipefail
g++ -std=c++20 -Wall -Wextra -O3 -o "$d/scan" option_scan.cpp "$kernel/option_cells.so"
"$d/scan" > "$d/values";sha256sum "$d/values";wc -c "$d/values";date -u
python3 -B option_summary.py "$kernel" "$d/values" "${@:3}" | cmp - option_summary.json
python3 -B option_numpy.py "$d/values" | cmp - option_numpy.json
