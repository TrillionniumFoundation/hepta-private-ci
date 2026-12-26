#!/usr/bin/env bash
set -euo pipefail
umask 077
python3 -B - "$1" "$2" <<'PY'
from pathlib import Path
import sys
from artifact_set import build_pinned
name = "return_cells"
build_pinned(Path(sys.argv[1]),Path(sys.argv[2]),{name:name},
             {"return_accumulate":3,"return_choose":4},
             {name:"5df142a01f3e0cbf08c4a5467974fa8a7e5b7ce0c7eddb9d899481f497c50351"})
PY
