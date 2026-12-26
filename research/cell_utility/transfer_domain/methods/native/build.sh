#!/usr/bin/env bash
set -euo pipefail
src=$(cd "$(dirname "$0")" && pwd)
dest=${CELL_BIN:?set CELL_BIN to the native release directory}
args=()
shopt -s nullglob
for dep in codex_hepta_types codex_hepta_neuron serde serde_json; do
    candidates=("$dest/deps/lib$dep"-*.rlib)
    [[ ${#candidates[@]} == 1 ]] || { echo "missing or ambiguous $dep" >&2; exit 1; }
    args+=(--extern "$dep=${candidates[0]}")
done
rustc --edition=2024 -Dwarnings -O -L dependency="$dest/deps" "${args[@]}" "$src/bank.rs" -o "$dest/method-bank"
