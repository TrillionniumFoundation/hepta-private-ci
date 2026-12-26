#!/usr/bin/env bash
set -euo pipefail
umask 077
python3 -B - "$1" "$2" <<'PY'
from pathlib import Path
import sys
from artifact_set import build_pinned
name = "exchangeable_cells"
build_pinned(Path(sys.argv[1]),Path(sys.argv[2]),{name:name},
             {"exchangeable_weight":2},
             {name:"2938122777b71cfb701e70e59c6ff772ee8eb61d7d925a0fc2b82b4acb84ba3c"})
PY
