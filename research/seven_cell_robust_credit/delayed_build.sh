#!/usr/bin/env bash
set -euo pipefail
umask 077
python3 -B - "$1" "$2" <<'PY'
from pathlib import Path
import sys
from artifact_set import build_pinned
name = "delayed_cells"
build_pinned(Path(sys.argv[1]),Path(sys.argv[2]),{name:name},
             {"delayed_read":3},
             {name:"27891a0ae70e6d9e4cdee7b635eb8f15f0f374e55336c97d0375523ad4b81401"})
PY
