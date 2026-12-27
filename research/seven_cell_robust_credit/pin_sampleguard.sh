#!/usr/bin/env bash
set -euo pipefail
umask 077
python3 -B - "$1" "$2" <<'PY'
from pathlib import Path
import sys
import artifact_set
artifact_set.HERE = Path.cwd()
name = "sampleguard"
assert artifact_set.digest(Path(name+".hepta"))=="d162f4d0c07713b4e4272dedde0c26e8359a0c68a2675cb3f5ab26f4f76e2e16"
artifact_set.build_pinned(Path(sys.argv[1]).resolve(),Path(sys.argv[2]).resolve(),{name:name},{name:3},
                          {name:"2242bea5ad10b7338fafb234d40b10e36d49d7cea12acd4c8fa1053f826f1a9d"})
PY
