#!/usr/bin/env bash
set -euo pipefail
umask 077
python3 -B - "$1" "$2" <<'PY'
from pathlib import Path
import sys
from artifact_set import build_pinned
name = "atomarchive_cells"
build_pinned(Path(sys.argv[1]),Path(sys.argv[2]),{name:name},
             {"archive_encode":2,"archive_restore":1},
             {name:"29a98c7b1148b0e639caad78d9f25ad2543f7f076b69462f6f99ecfccfd777c5"})
PY
