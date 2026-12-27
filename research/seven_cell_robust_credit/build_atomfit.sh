#!/usr/bin/env bash
set -euo pipefail
umask 077
python3 -B - "$1" "$2" <<'PY'
from pathlib import Path
import sys
from artifact_set import build_pinned
name = "atomfit_cells"
build_pinned(Path(sys.argv[1]),Path(sys.argv[2]),{name:name},
             {"atom_sensor":2,"atom_memory":3,"atom_fit":2},
             {name:"41a6e59dfd2d0a384f7af3158c333ecbce9d43c932fb5aee5bbade0ed4e1dd7c"})
PY
