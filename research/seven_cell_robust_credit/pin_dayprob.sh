#!/usr/bin/env bash
set -euo pipefail
umask 077
python3 -B - "$1" "$2" <<'PY'
from pathlib import Path
import sys
import artifact_set
artifact_set.HERE = Path.cwd()
name = "dayprob"
assert artifact_set.digest(Path(name+".hepta"))=="5dd45035f658c03d622d03090b9a514e30e6f80908fdb39290d496c259b48011"
artifact_set.build_pinned(Path(sys.argv[1]).resolve(),Path(sys.argv[2]).resolve(),{name:name},{name:4},
                          {name:"ef91b4f105fb894ec4b980a9a73e167713fbfedc6b39e58bde32ec78fd01fefe"})
PY
