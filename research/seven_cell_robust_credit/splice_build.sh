#!/usr/bin/env bash
set -euo pipefail
umask 077
python3 -B - "$1" "$2" <<'PY'
from pathlib import Path
import sys
from artifact_set import build_pinned
name = "splice_cells"
build_pinned(Path(sys.argv[1]),Path(sys.argv[2]),{name:name},
             {"merge_actions":2},
             {name:"517d3ecb523bc89ff86dc21d934414885f855f17b0e057f6204475910fb9abd7"})
PY
