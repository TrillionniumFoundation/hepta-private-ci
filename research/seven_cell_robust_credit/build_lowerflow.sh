#!/usr/bin/env bash
set -euo pipefail
umask 077
python3 -B - "$1" "$2" <<'PY'
from pathlib import Path
import sys
from artifact_set import build_pinned
name = "lowerflow_cells"
build_pinned(Path(sys.argv[1]),Path(sys.argv[2]),{name:name},
             {"lower_mix":3},
             {name:"968908b4fd598d6228bd908b1fcb625f3cccea7f100fcce031b48948d8b08de5"})
PY
