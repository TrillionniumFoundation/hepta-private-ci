#!/usr/bin/env bash
set -euo pipefail
umask 077
python3 -B - "$1" "$2" <<'PY'
from pathlib import Path
import sys
from artifact_set import build_pinned

pins = {
    "weightmoment_cells": "75f8ea5ff1fc2f9139ff519b5c602d20d9b13f9ca0ed942d0c3b0835b5da5dff",
    "panelprefix_cells": "6cce5c68689bb5a35c2034f81c8804b047ff60f3496e562edc062ec531e2befb",
    "dyadicgate_cells": "e0cd779244707f392c5f4f7ca08b055df55aa0482da5e7f0d44ecd892ea0188d",
}
arity = {"moment_weight": 3, "prefix_gate": 2, "dyadic_exclude": 2}
build_pinned(Path(sys.argv[1]), Path(sys.argv[2]), {name: name for name in pins}, arity, pins)
PY
