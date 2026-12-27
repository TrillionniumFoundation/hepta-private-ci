#!/usr/bin/env bash
set -euo pipefail
umask 077
python3 -B - "$1" "$2" <<'PY'
from pathlib import Path
import sys
from artifact_set import build_pinned
name = "fee_cells"
build_pinned(Path(sys.argv[1]),Path(sys.argv[2]),{name:name},
             {"admit_fee":5},
             {name:"199b77dc08d8238cb7d02cb459c4f9006896abf90072297d840e04b8d88b753d"})
PY
