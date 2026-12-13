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
function qualify_agentd() {
  local log
  log=$(mktemp "$D/agentd.XXXXXX")
  cargo test --locked -p codex-hepta-agentd --lib "$@" | tee "$log"
  grep -Eq '^test result: ok\. [1-9][0-9]* passed' "$log"
  if [[ "$1" == native_v4_ ]]; then
    grep -Eq 'native_v4_signed_objective_start_reaches_seven_owners_and_same_queue \.\.\. ok' "$log"
  fi
}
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
  grep -Eq '^test result: ok\. [1-9][0-9]* passed' "$log"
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

cp "$ROOT/qualification/cell-split-combined-20261209/directory_fsync_fault.c" "$D/fs-test.c"
test "$(git hash-object "$D/fs-test.c")" = 47b739b63341539d78651542b6867bdfd5b7bc79
cc -shared -fPIC -Wall -Wextra -Werror -o "$D/fs-test.so" "$D/fs-test.c"
cargo test -p codex-hepta-runtime --lib --locked --no-run --message-format=json 2>"$D/norun.stderr" > "$D/binary-tests.json"
BIN=$(python3 - "$D/binary-tests.json" <<'PY'
import json,sys
x=[json.loads(b) for b in open(sys.argv[1])]
l=[r["executable"]for r in x if r.get("executable") and r['target']['name']=='codex_hepta_runtime' and r.get('profile',{}).get('test')]
assert len(l)==1
print(l[0])
PY
)
env LD_PRELOAD="$D/fs-test.so" "$BIN" audit_directory_sync_error --ignored --test-threads=1 --nocapture >"$D/fsync.log" 2>&1 || (tail -15 "$D/fsync.log";exit 1)
tail -6 "$D/fsync.log"
grep -Eq '^test result: ok\. [1-9][0-9]* passed' "$D/fsync.log"
qual_run release0 --release -p codex-hepta-learning-ledger --lib signed_product_history_curve_append_lookup_reopen_and_exact_retry -- --ignored --nocapture --test-threads=1
qual_run release1 --release -p codex-hepta-memory-retrieval --lib -- --test-threads=4
qual_run release2 --release -p codex-hepta-memory-retrieval --lib -- --ignored --nocapture --test-threads=1
