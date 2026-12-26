#!/usr/bin/env bash
# Verify existing inputs only. The build step reuses release artifacts of native/Cargo.toml.
set -euo pipefail
base=$(cd "$(dirname "$0")/.." && pwd)
cd "$base"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
: "${CHAIN:?use the local Trillionnium-Chain repository root}"
: "${TAU:?use the directory of six public simulations}"
: "${CELL_BIN:?use an isolated native release directory}"
: "${TRNM_CHECKPOINT_BIN:?set absolute path to real checkpoint executable}"
[[ "$TRNM_CHECKPOINT_BIN" = /* && -x "$TRNM_CHECKPOINT_BIN" ]]
: "${MINI_TREE:?path to the local tau2 Git repository}"
: "${AGENTS_SDK_TREE:?path to the pinned Agents SDK Git repository}"
export MINI_TREE AGENTS_SDK_TREE CHAIN TAU CELL_BIN TRNM_CHECKPOINT_BIN
export TEMPORAL_BIN="$CELL_BIN/temporal"
test -x "$CELL_BIN/head_contract_merge"
test -x "$CELL_BIN/replay"
test -x "$CELL_BIN/native_route"
test -x "$TEMPORAL_BIN"
if [[ "${1:-}" != "--already-built" ]]; then
  rustc --edition 2024 -C target-feature=+crt-static -C strip=symbols -O \
    federation/minimal/worker.rs -o "$CELL_BIN/federation-worker"
  bash transfer_domain/dispatch/build.sh
  bash transfer_domain/dispatch/feedback/build.sh
  bash transfer_domain/dispatch/feedback/lifecycle/build.sh
  bash transfer_domain/methods/native/build.sh
  bash neuro_joint/adaptive/build.sh
  bash neuro_joint/adaptive/build_ties.sh
fi
for bin in federation-worker dispatch feedback lifecycle adaptive ties method-bank; do
  test -x "$CELL_BIN/$bin"
done
python3 -B -m recheck.verify "$CHAIN"
python3 -B -m recheck.transfer "$MINI_TREE" | cmp - recheck/transfer.json
if [[ -n "${SLURP_TREE:-}" ]]; then
  python3 -B -m recheck.extension "$SLURP_TREE" | cmp - recheck/extension.json
fi
if [[ -n "${TARGET:-}" || -n "${BITEXT:-}" ]]; then
  python3 -B -m recheck.exposure "${TARGET:?}" "${BITEXT:?}" | cmp - recheck/exposure.json
fi
if [[ -n "${SGD_TREE:-}" ]]; then
  python3 -B -m recheck.dialogue "$SGD_TREE" | cmp - recheck/dialogue.json
  python3 -B -m recheck.methods "$SGD_TREE" | cmp - recheck/methods.json
fi
python3 -B -m unittest discover -v
cd "$CHAIN"
bash scripts/project-preflight.sh
cd qualification/trajectory-useful-learning
python3 -B -m unittest discover -v
