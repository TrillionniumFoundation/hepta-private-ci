#!/usr/bin/env bash
set -euo pipefail
umask 077
python3 -B - "$1" "$2" <<'PY'
from pathlib import Path
import sys
from artifact_set import build_pinned
name = "contrast_gate_cells"
build_pinned(Path(sys.argv[1]),Path(sys.argv[2]),{name:name},
             {"context_key":4,"pair_risk":4},
             {name:"b96fda75eb3fa69c084bf317d3e627992b43dc689e0864242f59de436202543f"})
PY
