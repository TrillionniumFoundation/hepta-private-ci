#!/usr/bin/env bash
set -euo pipefail
umask 077
python3 -B - "$1" "$2" <<'PY'
from pathlib import Path
import sys
from artifact_set import build_pinned
name = "panel_cells"
build_pinned(Path(sys.argv[1]),Path(sys.argv[2]),{name:name},
             {"panel_accept":5},
             {name:"7c01539c7cddb99ec130ca03930139b20c584f78628a7cd1379547f4be5ff5cc"})
PY
