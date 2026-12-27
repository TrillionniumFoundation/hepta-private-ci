#!/usr/bin/env bash
set -euo pipefail
umask 077
python3 -B - "$1" "$2" <<'PY'
from pathlib import Path
import sys
from artifact_set import build_pinned
name = "offset_cells"
build_pinned(Path(sys.argv[1]),Path(sys.argv[2]),{name:name},
             {"terminal":4},
             {name:"32fa320ac86f9c7f8f560af8d18f089d6aa827357df5c741e83ac8d92f6a3208"})
PY
