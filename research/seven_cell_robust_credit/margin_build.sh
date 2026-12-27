#!/usr/bin/env bash
set -euo pipefail
umask 077
python3 -B - "$1" "$2" <<'PY'
from pathlib import Path
import sys
from artifact_set import build_pinned
name = "margin_cells"
build_pinned(Path(sys.argv[1]),Path(sys.argv[2]),{name:name},
             {"term":2,"prefer":2},
             {name:"d4c74df632d3197d1134000860831f36c13da450c2a957536131fe34cdd3dda9"})
PY
