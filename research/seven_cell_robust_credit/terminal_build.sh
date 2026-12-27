#!/usr/bin/env bash
set -euo pipefail
umask 077
python3 -B - "$1" "$2" <<'PY'
from pathlib import Path
import sys
from artifact_set import build_pinned
name = "terminal_cells"
build_pinned(Path(sys.argv[1]),Path(sys.argv[2]),{name:name},
             {"choose_side":3},
             {name:"d19a11df84564d5a7b8258ac16abc9b819b1470f0be8c29b394e893c8c95b952"})
PY
