#!/usr/bin/env bash
set -euo pipefail
umask 077
python3 -B - "$1" "$2" <<'PY'
from pathlib import Path
import sys
import artifact_set
artifact_set.HERE = Path.cwd()
name = "actionrange"
assert artifact_set.digest(Path(name+".hepta"))=="f17b393d6b90f1249971580feced5617ef9e27ece7ad4c51cedb4d47908118b0"
artifact_set.build_pinned(Path(sys.argv[1]).resolve(),Path(sys.argv[2]).resolve(),{name:name},{name:5},
                          {name:"ce31a83a89922f5ca6b0dfa4c824b2844e49c376fe8a3d1476bed47c16e7d858"})
PY
