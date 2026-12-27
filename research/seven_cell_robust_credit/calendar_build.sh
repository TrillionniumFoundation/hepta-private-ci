#!/usr/bin/env bash
set -euo pipefail
umask 077
python3 -B - "$1" "$2" <<'PY'
from pathlib import Path
import sys
from artifact_set import build_pinned
name = "calendar_cells"
build_pinned(Path(sys.argv[1]),Path(sys.argv[2]),{name:name},
             {"adjust":3,"admit":5},
             {name:"cbfb79b62194e4ce3d14d333844eddf89bcfb1f5a00c20c01000767b6e0c77c1"})
PY
