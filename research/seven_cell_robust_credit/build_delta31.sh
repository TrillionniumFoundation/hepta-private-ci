#!/usr/bin/env bash
set -euo pipefail
umask 077
python3 -B - "$1" "$2" <<'PY'
from pathlib import Path
import sys
import artifact_set
artifact_set.HERE = Path.cwd()
name = "delta31"
artifact_set.build_pinned(Path(sys.argv[1]),Path(sys.argv[2]),{name:name},{name:3},
                          {name:"4f39589f28e49d47758437a8688ade6a801012d3fbe69ffea38c4bf81845a1bc"})
PY
