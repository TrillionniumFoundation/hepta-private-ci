#!/usr/bin/env bash
set -euo pipefail
umask 077
python3 -B - "$1" "$2" <<'PY'
from pathlib import Path
import sys
from artifact_set import build_pinned
name = "routing_cells"
build_pinned(Path(sys.argv[1]),Path(sys.argv[2]),{name:name},
             {"routing_score":6,"routing_decide":2},
             {name:"e125b14949f3f13f011ea80f9810d0b7634c13df82d6a7f95d90cd28acb723df"})
PY
