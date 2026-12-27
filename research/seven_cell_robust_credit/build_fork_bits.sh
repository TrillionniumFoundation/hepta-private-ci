#!/usr/bin/env bash
set -euo pipefail
umask 077
python3 -B - "$1" "$2" <<'PY'
from pathlib import Path
import sys
import artifact_set
artifact_set.HERE = Path.cwd()
name = "fork_bits"
artifact_set.build_pinned(Path(sys.argv[1]),Path(sys.argv[2]),{name:name},{name:3},
                          {name:"614ff225f787838cc9701dcc833ee5636622678020d6819c4084f32b95550904"})
PY
