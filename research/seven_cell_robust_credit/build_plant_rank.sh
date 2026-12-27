#!/usr/bin/env bash
set -euo pipefail
umask 077
python3 -B - "$1" "$2" <<'PY'
from pathlib import Path
import sys
import artifact_set
artifact_set.HERE = Path.cwd()
name = "plant_rank"
artifact_set.build_pinned(Path(sys.argv[1]),Path(sys.argv[2]),{name:name},{name:3},
                          {name:"a34d4bfac702388a127e910e0db013f79d8958146e6e015cf8ec1e904c49c1d8"})
PY
