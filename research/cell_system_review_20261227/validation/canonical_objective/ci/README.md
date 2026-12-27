# Task-only standard gate for the frozen Objective candidate

These files add one workflow and one driver for `work/cell-invocation-222d`.
They do not modify existing aggregate checks, activate a canonical provider,
or publish source automatically. The parent reviews and pushes the workflow.

The control checkout is the workflow commit. A second checkout at
`9f1ae4287ce04762858634d5551618aa94c6cfb4` receives the exact frozen 3bb patch
from `research/cell_system_review_20261227/validation/canonical_objective/recovered_candidate`.
Both checkout actions use read-only contents permission and discard persisted
credentials. No user secrets, sysctl changes, sandbox overrides, or network
environment overrides are added. The job is limited to the task branch, with
90 minutes overall and 75 minutes for the native gate; concurrency never
cancels an already running attempt.

## Source and gate contract

The driver pins the bytes and SHA256 of the patch, 17-file identity, source/test
binding, and prior-observation files. Preparation requires a clean exact
baseline, applies the patch, registers new files with intent-to-add, and checks
all 17 file identities and the entire canonical patch SHA. The original dirty
diff remains available to `just fmt`; an empty formatting pass cannot satisfy
the gate.

The protected inventory includes every tracked Cargo.toml and Cargo.lock,
MODULE.bazel and its lock, toolchain and formatting configurations, justfile,
standard scripts, Cargo/nextest configs, and original V8 setup sources. The
existing V8 action resolves its version from the control checkout. Its action,
three imported helper modules, Cargo.lock, and MODULE.bazel must therefore be
byte-identical to the subject baseline before that action runs.

The runner installs the repository's original Linux build prerequisites and
pinned Rust 1.96.0, just 1.58.0, and nextest 0.9.154. It uses one Cargo build job,
no incremental compilation, an absolute target directory outside the subject,
and a fresh mode-0700 short temporary directory under `/tmp`.

The actual native sequence is:

```text
cargo build --locked --profile dev-small -p codex-cli --bin codex
just test -p codex-hepta-agentd --locked --retries 0 --cargo-profile dev-small
just fix -p codex-hepta-agentd --locked --profile dev-small
just fmt
git diff --check
```

The CLI build runs in `subject/codex-rs`; the root justfile selects that same
directory for its recipes. The executable must be the real built
`$CARGO_TARGET_DIR/dev-small/codex`, whose identity is recorded. No replacement
process or fabricated binary path is supplied.

Passing requires exactly 331 unique JUnit cases, no failure/error/skipped nodes,
and exactly one passing case for each of the nine frozen mandatory names.
The six original default ignored names are separately recorded and must remain
absent from the JUnit. The nextest summary must still report 331 tests run and
six skipped. The ignored subprocess entrypoint is not misrepresented as a
standalone executed case. There is no test filter or direct cargo test.

After fix/fmt, the final 17 source bytes, changed-path set, complete patch,
and protected inputs must still match the tested frozen candidate. Any lint
rewrite creates a failed gate with both tested and final identities retained;
it cannot silently inherit the earlier tests' result.

## Evidence and failure handling

Each subprocess writes separate stdout/stderr logs and records command,
working directory, status, wall time, child user/system CPU, and maximum child
RSS. The cost scope excludes setup actions and is not a dedicated-host speed
benchmark. The driver never prints an unrestricted environment dump.

Evidence writes require an admitted owner that binds the driver, paths, frozen
candidate, and GitHub run identity. Preparation can only create a fresh output
directory. Run admission checks the prepared owner and source before creating
a one-use stage marker. Duplicate preparation, a second run against a terminal
result, and a collector from another invocation are rejected without changing
the earlier RESULT or artifact manifest. A legitimate same-owner collector
retains failed JUnit reports. CARGO_BUILD_TARGET is recorded without setting it.

JUnit is copied after any completed test command, including failure, from all
three known report locations. A fresh checkout and target reject stale reports.
Preparation, tested source, final source copies, protected-input snapshots,
full final diff, all logs, RESULT.json, and an artifact identity manifest are
preserved. An always-run collector handles setup failures or an interrupted
run, and the workflow uploads the evidence directory even when a gate fails.
A job or runner terminated before the always steps execute can still prevent
artifact delivery; the workflow's own logs remain the source for that event.

`prepare` intentionally runs no Rust command. Its successful status is
`prepared_not_executed`, never `passed`. The local validation record covers
Python/YAML syntax, gate-verifier regressions, and one complete preparation
against an independent baseline checkout. It is not native test evidence.

The parent can resume the separate provider-budget candidate only after this
gate's real result, with a newly bound actual predecessor. The separate
uncertain H presence request remains under its original lifecycle and is not
restarted by this workflow.
