# Reproduce the disposable history check

This is an ignored integration test for a local, synthetic owner and a loopback
provider. It requires the existing private B04 harness, its test-only final-use
issuer, a disposable receiver, the public numerical fixture, and the pinned
development dependency mirror. It does not authorize retention of customer
data or access to an external service.

The helper reads six pinned source files. It never applies a patch, runs Cargo,
or changes a product setting. Its optional output is a private patch for a
fresh local checkout. Keep it out of the index of the test branch. The
experimental binary and its source changes must remain outside the branch.

## Reproduce the build inputs

From the test branch root, set these absolute paths in a disposable environment.

- `LAB` is a clean, independent, trusted local checkout of commit
  `1429b5d6000200a7352f18127bc6ffb57bf09266`. Give it a separate Git index.
- `CASE` is a new owner-only directory outside all checkouts.
- `MIRROR` is the existing offline `vendored.toml` for the pinned development inputs.
- `CARGO_TARGET_DIR` belongs solely to the controlled B04 test environment.
  Prepare its usual stock worker and population executable before this check.

Run the following in Bash with Python 3.11 or later. The generator validates
the input files and exact patch. Git separately verifies the entire base and
trial trees. The staged change below belongs only to the temporary checkout.

```bash
set -euo pipefail
umask 077
: "${LAB:?}" "${CASE:?}" "${MIRROR:?}" "${CARGO_TARGET_DIR:?}"
tool=codex-rs/hepta-agentd/tests/support/b04_history_fixture.py
test "$(git -C "$LAB" rev-parse --show-toplevel)" = "$LAB"
test "$LAB" != "$(git rev-parse --show-toplevel)"
test "$(git -C "$LAB" rev-parse HEAD)" = 1429b5d6000200a7352f18127bc6ffb57bf09266
test "$(git -C "$LAB" rev-parse 'HEAD^{tree}')" = d82f991e8895682b44b53b280ddf94ac4321c56f
test -z "$(git -C "$LAB" status --porcelain)"
python3 -BO "$tool" --checkout "$LAB"
python3 -BO "$tool" --checkout "$LAB" --write-patch "$CASE/fixture.patch"
git -C "$LAB" apply --check --index "$CASE/fixture.patch"
git -C "$LAB" apply --index "$CASE/fixture.patch"
test "$(git -C "$LAB" write-tree)" = 9b2079596fb669b3f43fff35e75c78d2ba402815
```

The expected patch has 2,917 bytes and SHA-256
`1d29cef438eb663963e4f8c23c5f8ee7a5ca94dfb44d80ed32ce4d2e53644a1d`.
The helper's four offline tests can also be run from its directory in the
unmodified test branch with `python3 -BO -m unittest test_b04_history_fixture`.

## Build one opt-in binary

Continue in the same isolated shell. Limit this build to the named target.
Record both digests, the verified trees, the Rust toolchain and the Cargo target and flags. Byte identity across different toolchains
or absolute build roots is not presumed.

```bash
stock="$CARGO_TARGET_DIR/debug/hepta-infer-worker"
trial="$CARGO_TARGET_DIR/debug/hepta-infer-worker-b04-retained"
test -x "$stock"
test ! -e "$trial"
test ! -L "$trial"
sha256sum "$stock" >"$CASE/stock.sha256"
(
  cd "$LAB/codex-rs"
  cargo build --config "$MIRROR" --locked --offline \
    -p codex-hepta-infer-worker-host --bin hepta-infer-worker-b04-retained
)
sha256sum --check "$CASE/stock.sha256"
test -x "$trial"
test ! -L "$trial"
sha256sum "$trial" >"$CASE/trial.sha256"
git -C "$LAB" apply --reverse --index "$CASE/fixture.patch"
test "$(git -C "$LAB" write-tree)" = d82f991e8895682b44b53b280ddf94ac4321c56f
test -z "$(git -C "$LAB" status --porcelain)"
```

## Run the isolated test

Use the ordinary B04 harness on the private test branch. Preserve its receiver,
public weight, model, population executable and mirror checks. Keep the stock
worker digest in `HEPTA_B04_WORKER_SHA256`. Set `HEPTA_B04_RETAINED_SHA256` to
the reviewed trial digest as 64 lower-case hexadecimal characters. The harness
must manage its own freshly primed receiver and local relay throughout this
command in the test branch's `codex-rs` directory.

```bash
just test --config "$MIRROR" -p codex-hepta-agentd --locked --offline \
  --test b04_ordinary --run-ignored only \
  -E 'test(=ordinary_turn_recovers_dispatch_copy_with_disposable_history)' \
  --test-threads 1 --retries 0 --success-output immediate --failure-output immediate
```

Only the first dispatch of the fourth synthetic request uses the trial worker.
It consumes a one-use file bound to the test Agent's temporary home. Both
reopens use the original stock executable. Require correlated terminal evidence
and identical output on the outstanding-dispatch copy, an independent thread
read for the same turn, unchanged primary journal, four service requests, eight
routing commands, one receiver admission, and removal of the temporary home.
A retained indeterminate reservation does not meet these criteria.

Do not keep the generated patch, disposable binary, fixture home or raw logs in
the repository. After recording the permitted metadata, discard the dedicated
test directories. Keep the existing ephemeral default for all regular users.

## Run the source-fixture unit tests

From this support directory, run `python3 -BO -m unittest test_b04_history_fixture`.
The tests materialize the six original source inputs from
`b04_history_inputs_v1.json.gz` in a temporary directory. The archive contains
source bytes from commit `7ae32fefd4c3a2dd8f2e838806166a054c0a572b`; every file
matches the original SHA-256 pin in `b04_history_fixture.py`.

This keeps historical reproduction independent of later worker implementation
changes. The original six input checks, 2,917-byte patch identity, read-only
source check, create-only output and private file permissions remain tested.
An additional case changes the driver after matching all six inputs and requires
the original source-identity rejection. The command-line reproducer continues
to require the explicitly selected, pinned checkout described above.
