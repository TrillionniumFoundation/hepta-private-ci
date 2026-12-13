#!/usr/bin/env bash
set -euo pipefail
export PATH="$HOME/.cargo/bin:$HOME/.local/bin:$PATH"
export RUSTUP_TOOLCHAIN=1.96.0 CARGO_PROFILE_TEST_DEBUG=0 CARGO_PROFILE_DEV_DEBUG=0 CARGO_INCREMENTAL=0 CARGO_BUILD_JOBS=5 RUST_MIN_STACK=16777216
D=$(mktemp -d)
echo "output $D"
git ls-tree -r --name-only -z HEAD research/cell-r10/hia research/cell-r10/rust | git checkout-index --stdin -z --prefix="$D/" --ignore-skip-worktree-bits
P="$D/research/cell-r10"
cd codex-rs
export HEPTA_R8_PANEL="$P/rust/intent.tsv" HEPTA_R9_WORKER="$P/hia/kernel.py"
cp .config/nextest.toml "$D/nextest.toml"
cat >>"$D/nextest.toml" <<'TOML'

[[profile.local.overrides]]
filter = 'test(native_v4_hia_192_signed_agentd_events_round_trip)'
slow-timeout = { period = "30s", terminate-after = 20 }
TOML
function run_replay_test() {
  local test_name="$1" dest="$2"
  export HEPTA_R9_QUEUE_TRACE="$D/$dest.tsv"
  just test --config-file "$D/nextest.toml" -p codex-hepta-agentd --lib --run-ignored only "$test_name" > "$D/$dest.log" 2>&1 || { tail -30 "$D/$dest.log"; return 1; }
  tail -4 "$D/$dest.log"
  cmp "$D/$dest.tsv" "$P/rust/native.tsv"
}
run_replay_test native_hia_bound_replay_round_trip queue
run_replay_test native_v4_hia_agentd_selected_to_bound_replay_round_trip v4
export HEPTA_R9_WORKER="$P/hia/v4worker.py" HEPTA_R9_EVENT_TRACE="$D/events.tsv"
run_replay_test native_v4_hia_192_signed_agentd_events_round_trip v4e
sha256sum "$D"/*.tsv
python3 - "$D/events.tsv" "$P/rust/events.expected" <<'PY'
import sys
a,b=([r.split() for r in open(filename)]for filename in sys.argv[1:])
assert len(a)==len(b)==192 and all(len(t)==10 and t[:8]==u for t,u in zip(a,b))
assert len({v for line in a for v in line[-2:]})==384
print('192 event rows and 384 distinct identifiers OK')
PY
