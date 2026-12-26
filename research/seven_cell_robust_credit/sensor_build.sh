#!/usr/bin/env bash
set -euo pipefail
umask 077
python3 -B - "$1" "$2" <<'PY'
from pathlib import Path
import sys
from artifact_set import build_pinned
name = "sensor_cells"
build_pinned(Path(sys.argv[1]),Path(sys.argv[2]),{name:name},
             {"sensor_bit":3},
             {name:"8bbfef8feba4fa375554ed37420f92298283e9d15281830c28d9e3b372607ad3"})
PY
