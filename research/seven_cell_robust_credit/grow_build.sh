#!/usr/bin/env bash
set -euo pipefail
umask 077
python3 -B - "$1" "$2" <<'PY'
from pathlib import Path
import sys
from artifact_set import build_pinned
name = "grow_cells"
build_pinned(Path(sys.argv[1]),Path(sys.argv[2]),{name:name},
             {"matches":3,"correct":6},
             {name:"b1c322f607c6b673edd566879db28d21c18aa271d32b443bb10f7f938eb0436b"})
PY
