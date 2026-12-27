#!/usr/bin/env bash
set -euo pipefail
umask 077
python3 -B - "$1" "$2" <<'PY'
from pathlib import Path
import sys
import artifact_set
artifact_set.HERE = Path.cwd()
name = "plant_share"
artifact_set.build_pinned(Path(sys.argv[1]),Path(sys.argv[2]),{name:name},{name:4},
                          {name:"c0193b1590226d60536235980bb90f1fc06171937c0335e4e16c5ba6086012a3"})
PY
