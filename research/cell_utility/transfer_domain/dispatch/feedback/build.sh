# Reuse the exact dispatch Rust definitions without changing the frozen file.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
dest=${CELL_BIN:?set CELL_BIN to the native release directory}
src="$here/../benchmark.rs"
expected=2320d274d44634f129fbe18a08e30fa96140a52182bc4525b064823b1a1cc4b4
printf '%s  %s\n' "$expected" "$src" | sha256sum -c -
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
# Keep the old implementation through its run() definition. Replace only main.
{ sed '/^fn main()/,$d' "$src"; cat "$here/feedback.rs"; } |
    rustc --edition=2024 --crate-name feedback -O -A dead_code -L dependency="$dest/deps" \
        "${args[@]}" - -o "$dest/feedback"
strip "$dest/feedback"
