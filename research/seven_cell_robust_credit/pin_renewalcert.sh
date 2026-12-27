#!/usr/bin/env bash
set -euo pipefail
umask 077
python3 -B - "$1" "$2" <<'PY'
from pathlib import Path
import sys
import artifact_set
artifact_set.HERE = Path.cwd()
name = "renewalcert"
assert artifact_set.digest(Path(name+".hepta"))=="59e51a075eb0f9b9e80671ee1bd03bbfa492468f8c65dec7ab577e13e9d039af"
artifact_set.build_pinned(Path(sys.argv[1]).resolve(),Path(sys.argv[2]).resolve(),{name:name},{name:5},
                          {name:"2d0747c2851d543f8706fc945577e93dc6c6facc62422ec25e0d7db7edc17d27"})
PY
