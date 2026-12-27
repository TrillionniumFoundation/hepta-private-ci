#!/usr/bin/env bash
set -euo pipefail
umask 077
python3 -B - "$1" "$2" <<'PY'
from pathlib import Path
import sys
import artifact_set
artifact_set.HERE = Path.cwd()
name = "daycenter"
assert artifact_set.digest(Path(name+".hepta"))=="3e249e7c132a21651e580a07a6d93fbd37274dfa4a9e869b65b359d4fe2a974b"
artifact_set.build_pinned(Path(sys.argv[1]).resolve(),Path(sys.argv[2]).resolve(),{name:name},{name:5},
                          {name:"d98d589e05c386a917627660e32cbec2f270a447c7d1e5076868c54c12e729bc"})
PY
