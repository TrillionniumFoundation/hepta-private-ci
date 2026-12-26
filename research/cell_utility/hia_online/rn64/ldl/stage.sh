#!/usr/bin/env bash
# Run from research/cell_utility. No checkout is modified.
set -euo pipefail
repo=$(realpath "$1")
inputs=$(realpath "$2")
dest=$(realpath -m "$3")
revision=4c1b7b8775acbbf4d68b36a42a313bb3a362e7a3
mkdir -m 700 "$dest"
git -C "$repo" archive "$revision" -- hepta docs pyproject.toml examples/hia_bootstrap \
    tools/check_hia_arm64_linked_function.py tools/check_hia_arm64_scalar_object.py \
    tools/generate_hia_artifact_publication.py tools/hia_artifact_publication_syscalls.S |
    tar x -C "$dest" --exclude=hepta/hia_episode_root_coin.py
cp -r "$inputs/native_core_budget_v1/overlay/." "$dest/"
export PYTHONPATH="$dest"
python -B - "$inputs" "$dest" <<'PY'
from pathlib import Path
from hashlib import sha256
import sys,json
from hia_online.rn64.ldl.check import pins,require
inputs,dest = map(Path,sys.argv[1:])
pins(inputs)
require(len(list((dest/"hepta").rglob("*.py")))==311,"python inventory")
require(sha256((dest/"pyproject.toml").read_bytes()).hexdigest()==
        "97b48ef4d10f96bab48f1149d8f4093e4080c4bfb9cb361a9e4951bbbf54eb0e","route")
frozen = json.loads((inputs/"native_core_budget_v1/FREEZE.json").read_bytes())
for name,spec in frozen["files"].items():
    if name.startswith("overlay/") or name=="test_core_step_budget.py":
        data = (inputs/"native_core_budget_v1"/name).read_bytes()
        require(len(data)==spec["bytes"] and sha256(data).hexdigest()==spec["sha256"],name)
PY
python -B "$inputs/native_core_budget_v1/test_core_step_budget.py"
