#!/usr/bin/env bash
set -euo pipefail
umask 077
python3 -B - "$1" "$2" <<'PY'
from pathlib import Path
import sys
import artifact_set
artifact_set.HERE = Path.cwd()
name = "rangepair"
assert artifact_set.digest(Path(name+".hepta"))=="fc278c5953f5d13b9a9b774f5fb14367a13ee3c558e11ac0eb6ae9d04084290f"
artifact_set.build_pinned(Path(sys.argv[1]),Path(sys.argv[2]),{name:name},{name:3},
                          {name:"771167a82f5b091fa2d8d8f76c3d2bb81b009f3236b42b5795e0b9112f349ef4"})
PY
