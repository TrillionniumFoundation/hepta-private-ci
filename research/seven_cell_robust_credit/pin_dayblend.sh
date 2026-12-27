#!/usr/bin/env bash
set -euo pipefail
umask 077
python3 -B - "$1" "$2" <<'PY'
from pathlib import Path
import sys
import artifact_set
artifact_set.HERE = Path.cwd()
name = "dayblend"
assert artifact_set.digest(Path(name+".hepta"))=="6e175183856fe04ec756540ec5c0a4a85478afb3c3341f4538e9161e3a8a132b"
artifact_set.build_pinned(Path(sys.argv[1]).resolve(),Path(sys.argv[2]).resolve(),{name:name},{name:5},
                          {name:"0c8f35cbc9f4505b27bb80cf1e57a56b62d6d0dcac866a3811be9ddc47a04cce"})
PY
