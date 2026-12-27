#!/usr/bin/env bash
set -euo pipefail
umask 077
python3 -B - "$1" "$2" <<'PY'
from pathlib import Path
import sys
from artifact_set import build_pinned
name = "sharecost_cells"
build_pinned(Path(sys.argv[1]),Path(sys.argv[2]),{name:name},
             {"benefit":4},
             {name:"027a70497a71c8e7008d97a5a70847d31b664ff900a3f86fa6c63e131f3a4a2d"})
PY
