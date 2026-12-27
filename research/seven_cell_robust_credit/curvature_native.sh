#!/usr/bin/env bash
set -euo pipefail
umask 077
python3 -B - "$1" "$2" <<'PY'
from pathlib import Path
import sys
from artifact_set import build_pinned
name = "curvature_cells"
build_pinned(Path(sys.argv[1]),Path(sys.argv[2]),{name:name},
             {"ndu_cap":3,"ndu_allow":3},
             {name:"c585f635706692705ff915f0b2818ad17b93b9054f59a4cd573bd5a9cd906eb4"})
PY
