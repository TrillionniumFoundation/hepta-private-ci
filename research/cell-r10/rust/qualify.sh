#!/usr/bin/env bash
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
ROOT=$(cd "$HERE/../../.." && pwd)
D=$(mktemp -d)
echo "Output $D"
mkdir "$D/afterfmt"
ln -s "$HERE" "$D/rust"
ln -s "$HERE/../hia" "$D/hia"
cd "$ROOT/codex-rs"
export RUSTUP_TOOLCHAIN=1.96.0 RUST_MIN_STACK=16777216 CARGO_PROFILE_TEST_DEBUG=0 CARGO_PROFILE_DEV_DEBUG=0 CARGO_INCREMENTAL=0
cargo build --locked -p codex-cli --bin codex
cargo test --locked -p codex-hepta-agentd --lib -- --test-threads=4
export HEPTA_R8_PANEL="$D/rust/intent.tsv" HEPTA_R9_WORKER="$D/hia/kernel.py"
function qualify_agentd() { cargo test --locked -p codex-hepta-agentd --lib "$@"; }
qualify_agentd native_v4_ -- --nocapture
export HEPTA_R9_QUEUE_TRACE="$D/afterfmt/queue.tsv"
qualify_agentd native_hia_bound_replay_round_trip -- --ignored --nocapture
cmp "$D/afterfmt/queue.tsv" "$D/rust/native.tsv"
export HEPTA_R9_QUEUE_TRACE="$D/afterfmt/v4.tsv"
qualify_agentd native_v4_hia_agentd_selected_to_bound_replay_round_trip -- --ignored --nocapture
export HEPTA_R9_WORKER="$D/hia/v4worker.py" HEPTA_R9_QUEUE_TRACE="$D/afterfmt/v4e.tsv" HEPTA_R9_EVENT_TRACE="$D/afterfmt/events.tsv"
qualify_agentd native_v4_hia_192_signed_agentd_events_round_trip -- --ignored --nocapture
sha256sum "$D/afterfmt"/*.tsv
for name in queue v4 v4e
do
  cmp "$D/afterfmt/$name.tsv" "$HERE/native.tsv"
done
python3 - "$D/afterfmt/events.tsv" "$HERE/events.expected" <<'PY'
from pathlib import Path
import sys
a,b=([line.split()for line in Path(f).read_text().splitlines()]for f in sys.argv[1:])
assert len(a)==len(b)==192 and all(len(t)==10 and t[:8]==u for t,u in zip(a,b))
assert len({v for line in a for v in line[-2:]})==384
PY
export HEPTA_R8_PANEL="$D/rust/intent.tsv" HEPTA_R9_WORKER="$D/hia/kernel.py" HEPTA_R9_TRACE="$D/shard.tsv"
function qual_run() {
  local name="$1"
  shift
  local log="$D/suite-$name.log"
  if ! cargo test --locked "$@" >"$log" 2>&1; then echo "$name ERROR"; grep -E 'panicked|FAILED|^error|test result:' "$log" |tail -6;return 1;fi
  echo "$name";grep 'test result:' "$log"
}
for mode in terminal_cell_owner decision_replay_binding native_terminal_capture_driver native_terminal_capture_durable_driver native_terminal_capture_durable_history plasticity_process_e2e;do
qual_run "$mode" -p codex-hepta-agentd --test "$mode" -- --test-threads=4
done
for suite in partitioned_replay_hia partitioned_owner_intent_panel durable_owner_history_and_concurrent_training_profile;do
qual_run "$suite" -p codex-hepta-agentd --test terminal_cell_owner "$suite" -- --ignored --nocapture
done
for target in bellman-operator learning-ledger learning-artifacts memory-retrieval neuron intelligence plasticity runtime;do
qual_run "$target" -p "codex-hepta-$target" --lib -- --test-threads=4
done
sha256sum "$D/shard.tsv" "$D/rust/native.tsv"
cmp "$D/shard.tsv" "$HERE/native.tsv"
