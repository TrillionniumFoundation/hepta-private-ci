#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
root="${1:-../../..}"
target="$(cd "$root/codex-rs" && cargo metadata --locked --format-version 1 --no-deps | python3 -c 'import json,sys;print(json.load(sys.stdin)["target_directory"])')/release"
(cd "$root/codex-rs" && cargo build --release --locked -p codex-hepta-neuron -p codex-hepta-types -p codex-hepta-learning-artifacts)
scratch="$(mktemp -d)"
trap 'rm -rf "$scratch"' EXIT
toolchain="$(cd "$root/codex-rs" && rustup which rustc)"
"$toolchain" --edition 2024 -Dwarnings -Copt-level=3 -L dependency="$target/deps" \
    --extern codex_hepta_neuron="$target/libcodex_hepta_neuron.rlib" \
    --extern codex_hepta_learning_artifacts="$target/libcodex_hepta_learning_artifacts.rlib" \
    --extern codex_hepta_types="$target/libcodex_hepta_types.rlib" \
    forward.rs -o "$scratch/forward"
"$scratch/forward" >"$scratch/observed.txt"
diff -u expected.txt "$scratch/observed.txt"
cat "$scratch/observed.txt"
