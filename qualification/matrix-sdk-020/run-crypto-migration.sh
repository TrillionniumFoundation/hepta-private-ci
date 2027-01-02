#!/usr/bin/env bash
# A real 0.18 producer and the current 0.20.1 consumer use separate locked graphs.
set -euo pipefail
root=$(git rev-parse --show-toplevel)
legacy=${HEPTA_MATRIX_LEGACY_SOURCE:?fixed historical producer checkout required}
artifacts=${HEPTA_SDK_ARTIFACTS:?fresh evidence directory required}
expected_legacy=ce4a8dd5ba6b6314aaddd7ff4cb1c46c2370e52e
test "$(git -C "$legacy" rev-parse HEAD)" = "$expected_legacy"
git -C "$legacy" diff --exit-code
git -C "$legacy" diff --cached --exit-code
test -z "$(git -C "$legacy" status --porcelain --untracked-files=normal)"
python3 "$root/qualification/matrix-sdk-020/test_evidence.py"
python3 "$root/qualification/matrix-sdk-020/evidence.py" prepare "$root" "$artifacts"
fixture=$(mktemp -d)
cleanup() {
  status=$?
  trap - EXIT
  printf '{"exit_code":%s}\n' "$status" > "$artifacts/exit.json"
  rm -rf "$fixture"
  exit "$status"
}
trap cleanup EXIT
printf '%s\n' "$expected_legacy" > "$artifacts/producer-source.txt"
git -C "$legacy" hash-object qualification/matrix-sdk-019/legacy-generator/Cargo.lock >> "$artifacts/producer-source.txt"
CARGO_HOME="${HEPTA_MATRIX_LEGACY_CARGO_HOME:-${CARGO_HOME:-$HOME/.cargo}}" \
  CARGO_TARGET_DIR="${RUNNER_TEMP:-$fixture}/hepta-legacy-crypto-target" cargo +1.96.0 run --locked \
  --manifest-path "$legacy/qualification/matrix-sdk-019/legacy-generator/Cargo.toml" \
  -- "$fixture/legacy" > "$artifacts/producer.log" 2>&1
cat "$artifacts/producer.log"
tar -czf "$artifacts/synthetic-sdk018-crypto-input.tar.gz" -C "$fixture/legacy" .
sha256sum "$artifacts/synthetic-sdk018-crypto-input.tar.gz" > "$artifacts/synthetic-sdk018-crypto-input.sha256"
cd "$root/codex-rs"
status=0
HEPTA_LEGACY_CRYPTO_FIXTURE="$fixture/legacy" just test --locked --retries 0 --no-tests=fail \
  -p codex-hepta-matrix-sdk --features crypto-migration-qualification --test crypto_store_upgrade \
  > "$artifacts/nextest.log" 2>&1 || status=$?
cat "$artifacts/nextest.log"
python3 "$root/qualification/matrix-sdk-020/evidence.py" finish "$root" "$artifacts" \
  real_018_crypto_state_migrates_without_rotating_keys_or_hepta_cursor "$status"
