#!/usr/bin/env bash
set -euo pipefail
umask 077
python3 -B - "$1" "$2" <<'PY'
from pathlib import Path
import sys
from artifact_set import build_pinned
name = "pairlog_cells"
build_pinned(Path(sys.argv[1]),Path(sys.argv[2]),{name:name},
             {"log_lower":1},
             {name:"a922831b9ee8932924265c6c7d276653bf9c81950a98a59f8a738b7a8dbd1285"})
PY
