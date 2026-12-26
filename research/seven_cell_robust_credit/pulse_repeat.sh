#!/usr/bin/env bash
# Run from this directory. Supply compiler, option image, NAB Git clone and a new absolute path.
set -euo pipefail
compiler=$1
option=$2
nab=$3
d=$4
work=$d
set -euo pipefail;export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python3 -B - "$compiler" "$work" <<'PY'
from pathlib import Path
import sys
from artifact_set import build_pinned
name="pulse_cells"
build_pinned(Path(sys.argv[1]),Path(sys.argv[2]),{name:name},
             {"pulse_issue":3,"pulse_step":3,"pulse_resolve":1},
             {name:"888a640f1106bc79624b7830bcfffaad434ddd52c38aff8da068a50059f17362"})
PY
cmp "$d/manifest.json" pulse_kernel.json
g++ -std=c++20 -O3 -Wall -Wextra -Werror -o "$d/check" pulse_scan.cpp "$d/pulse_cells.so"
"$d/check" | cmp - pulse_scan.json
python3 -B episode_fit.py "$option" "$nab" | cmp - episode_fit.json
python3 -B pulse_study.py "$d" "$nab" | cmp - pulse_study.json
