#!/usr/bin/env bash
set -euo pipefail
umask 077
python3 -B - "$1" "$2" <<'PY'
from pathlib import Path
import sys
from artifact_set import build_pinned
name = "group_credit_cells"
build_pinned(Path(sys.argv[1]),Path(sys.argv[2]),{name:name},
             {"group_cost":3},
             {name:"c0e0288701cbbd0902810a000d808eb006a30af8dd54300dbcf79741155de864"})
PY
