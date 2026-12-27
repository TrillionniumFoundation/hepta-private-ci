#!/usr/bin/env bash
set -euo pipefail
umask 077
python3 -B - "$1" "$2" <<'PY'
from pathlib import Path
import sys
from artifact_set import build_pinned
name = "fremont_rank_cells"
build_pinned(Path(sys.argv[1]),Path(sys.argv[2]),{name:name},
             {"load_score":6,"remaining":3},
             {name:"30be436bed2fd489a4607836476ba8ca65b3f96e445d33921006552f790e77f2"})
PY
