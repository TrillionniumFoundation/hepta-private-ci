#!/usr/bin/env bash
set -euo pipefail
umask 077
python3 -B - "$1" "$2" <<'PY'
from pathlib import Path
import sys
from artifact_set import build_pinned
name = "fieldblend_cells"
build_pinned(Path(sys.argv[1]), Path(sys.argv[2]), {name: name},
             {"field_blend": 4}, {name: "61291d8b0ab4741ce6fc37a003155d50835cbac479eed9f02ba5676d2f1cd392"})
PY
