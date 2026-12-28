# Use the exact frozen implementation, replacing only the executable entry point.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
dest=${CELL_BIN:?set CELL_BIN to the native release directory}
check() { printf '%s  %s\n' "$1" "$2" | sha256sum -c -; }
base="$here/../../benchmark.rs"
feedback="$here/../feedback.rs"
check 2320d274d44634f129fbe18a08e30fa96140a52182bc4525b064823b1a1cc4b4 "$base"
check dbe16fd876a18e9f55fcadffceb2f14f7238340e63892f8b1ec212374592782b "$feedback"
args=()
shopt -s nullglob
for dep in codex_hepta_types codex_hepta_neuron serde serde_json; do
    files=("$dest/deps/lib$dep"-*.rlib)
    if [[ ${#files[@]} != 1 ]]; then
        printf 'Expected one %s rlib in %s/deps\n' "$dep" "$dest" >&2
        exit 1
    fi
    args+=(--extern "$dep=${files[0]}")
done
{
    sed '/^fn main()/,$d' "$base"
    sed '/^fn main()/,$d' "$feedback"
    cat "$here/lifecycle.rs"
} | rustc --edition=2024 --crate-name lifecycle -O -A dead_code -L dependency="$dest/deps" \
     "${args[@]}" - -o "$dest/lifecycle"
strip "$dest/lifecycle"
