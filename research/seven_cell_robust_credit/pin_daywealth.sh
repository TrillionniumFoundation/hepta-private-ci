#!/usr/bin/env bash
set -euo pipefail
umask 077
python3 -B - "$1" "$2" <<'PY'
from pathlib import Path
import sys
import artifact_set
artifact_set.HERE = Path.cwd()
name = "daywealth"
assert artifact_set.digest(Path(name+".hepta"))=="914f8425a671e790b0a1145d1f88074ed74bb406cd08d442da87951798c5921f"
artifact_set.build_pinned(Path(sys.argv[1]).resolve(),Path(sys.argv[2]).resolve(),{name:name},{name:3},
                          {name:"60ab824f46569767870cbf94aa7245c08d1d52daee2ec5a33935a0ce1b192d15"})
PY
