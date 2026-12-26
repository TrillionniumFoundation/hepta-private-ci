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
src="$here/adaptive.rs"
printf '%s  %s\n' 1325ca863242d1ce47371f96de8e161b1194b5046a82971a39a08414ade73dfc "$src" |sha256sum -c -
# Only emit learned-only activations. Keep all sparse work and guards unchanged.
sed '/"trace":run/d;/"home":run/d;/"ring":run/d;/"ring_home":run/d;/"learned_home":run/d' "$src" |
  rustc --edition=2024 -O --crate-name ties -L dependency="$dest/deps" "${args[@]}" - -o "$dest/ties"
strip "$dest/ties"
