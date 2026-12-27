#!/usr/bin/env bash
set -euo pipefail
umask 077
python3 -B - "$1" "$2" <<'PY'
from pathlib import Path
import sys
import artifact_set
artifact_set.HERE = Path.cwd()
name = "pair_renew"
artifact_set.build_pinned(Path(sys.argv[1]),Path(sys.argv[2]),{name:name},{"renew24":4,"renew31":4},
                          {name:"b5dc82724be12115b3d3492a444d6018d7f8c934bf2e5ff50ae5d298e4e5cf44"})
PY
