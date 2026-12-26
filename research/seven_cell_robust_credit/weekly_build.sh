#!/usr/bin/env bash
set -euo pipefail
umask 077
python3 -B - "$1" "$2" <<'PY'
from pathlib import Path
import sys
from artifact_set import build_pinned
name = "weekly_cells"
build_pinned(Path(sys.argv[1]),Path(sys.argv[2]),{name:name},
             {"weekly_key":4},
             {name:"300c3cbef304df0bb9da78f26d113e4cdef3c975e9924e8cd4f096861ad5853f"})
PY
