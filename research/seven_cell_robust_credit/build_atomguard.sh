#!/usr/bin/env bash
set -euo pipefail
umask 077
python3 -B - "$1" "$2" <<'PY'
from pathlib import Path
import sys
from artifact_set import build_pinned
name = "atomguard_cells"
build_pinned(Path(sys.argv[1]),Path(sys.argv[2]),{name:name},
             {"archive_guard":1,"archive_open":1},
             {name:"4ce333bdba5d1228090b6f089f4468a3ec91ed7ea427dea1b7a930596ae693c5"})
PY
