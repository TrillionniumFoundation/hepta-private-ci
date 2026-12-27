#!/usr/bin/env bash
set -euo pipefail
umask 077
python3 -B - "$1" "$2" <<'PY'
from pathlib import Path
import sys
from artifact_set import build_pinned
name = "tvstop_cells"
build_pinned(Path(sys.argv[1]),Path(sys.argv[2]),{name:name},
             {"crossing":5,"debit":3,"stop_if":5},
             {name:"ef61451b5c5b40fe8f5e43b88be5de7cf854117c0ac105d249167ec4d0b56db6"})
PY
