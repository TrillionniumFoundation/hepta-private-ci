#!/usr/bin/env bash
set -euo pipefail
umask 077
python3 -B - "$1" "$2" <<'PY'
from pathlib import Path
import sys
from artifact_set import build_pinned
name = "calendar_moment_cells"
build_pinned(Path(sys.argv[1]),Path(sys.argv[2]),{name:name},
             {"moment_error":4},
             {name:"a52e94d0a45fb80c9583888aadd40dfa76e6bad245b0822ed8c0c962e75e14ad"})
PY
