# Run after building the native/Cargo.toml release in a clean target tree.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
dest=${CELL_BIN:?set CELL_BIN to the native release directory}
args=()
shopt -s nullglob
for dep in codex_hepta_types codex_hepta_neuron serde serde_json; do
    candidates=("$dest/deps/lib$dep"-*.rlib)
    if [[ ${#candidates[@]} != 1 ]]; then
        printf 'Expected one %s rlib in %s/deps\n' "$dep" "$dest" >&2
        exit 1
    fi
    args+=(--extern "$dep=${candidates[0]}")
done
rustc --edition=2024 -O -L dependency="$dest/deps" "${args[@]}" "$here/benchmark.rs" -o "$dest/dispatch"
strip "$dest/dispatch"
