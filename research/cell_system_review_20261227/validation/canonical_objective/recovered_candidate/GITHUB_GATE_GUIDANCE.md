# Standard gate on a separate GitHub runner

This is source-based driver guidance. No workflow was created or triggered by
the architecture/runtime agent, and no GitHub-runner validation is claimed.

## Bind the exact source and preserve formatting scope

Use an isolated full checkout or worktree at baseline
`9f1ae4287ce04762858634d5551618aa94c6cfb4`, and apply the frozen 3bb patch there.
Verify its whole-file SHA256 first, then every one of the 17 file identities.
Keep the workflow/control checkout separate. Record both the workflow commit
and the tested baseline-plus-patch identity. Record all original Cargo
manifests, Cargo locks, and `MODULE.bazel.lock` before and after the gate.

`scripts/format.py` defaults to the dirty diff from HEAD. If a workflow checks
out an already committed candidate and runs bare `just fmt`, formatting can
silently examine no changed files. A baseline checkout plus an uncommitted
patch preserves the exact original `just fmt` behavior. Register newly added
files using `git add --intent-to-add --all`, as the original standard driver
does. Another supported form is `just fmt --base <exact baseline>`, but record
that explicit command change if choosing it. Do not use an empty format pass
as a successful validation of the changed Rust files.

## Build and runtime prerequisites

At the pinned baseline, the repository's Linux nextest workflow installs
`build-essential`, `pkg-config`, `libcap-dev`, and `bubblewrap`. The existing
Rust toolchain action is pinned to Rust 1.96.0. Match the ROG tool versions
when feasible and record actual versions: rustc 1.96.0, just 1.58.0, and
cargo-nextest 0.9.154. Provision rustfmt and clippy. Do not substitute missing
tools with a reduced test command or changed dependency resolution.

The source references for these recommendations are:

- `.github/workflows/rust-ci-full-nextest-platform.yml` at the exact baseline.
- `justfile`, `scripts/format.py`, and `scripts/run-nextest.py` at that baseline.
- `codex-rs/hepta-agentd/tests/support/native_capture_driver_host.rs`, which
  calls `codex_utils_cargo_bin::cargo_bin("codex")`.

Run the required CLI build from `codex-rs` using the same absolute
`CARGO_TARGET_DIR`, same toolchain, and same `dev-small` profile as the test:

```text
cargo build --locked --profile dev-small -p codex-cli --bin codex
```

With no cross-compilation `--target` argument, the real resulting executable is
`$CARGO_TARGET_DIR/dev-small/codex`. The failing integration tests already use
that fallback. A fabricated `CARGO_BIN_EXE_codex`, shim, or substitute process
is not appropriate. Hash and record the actual built executable and the
command/working-directory/source/lock identity that produced it.

The full repository Linux nextest workflow also builds a standalone
`codex-linux-sandbox` runtime helper. A source search of this scoped Agentd
suite found direct helper resolution only for `codex` and
`codex-hepta-agentd`. Do not claim that this scoped suite has already proved a
missing Linux-sandbox helper prerequisite. If an actual fresh-run diagnostic
requires it, use the original workspace package and record the additional
build explicitly.

Existing workflows also show host sysctl changes for user namespaces. Those
are not part of this candidate or its ROG standard driver. Do not silently
copy them, alter sandbox/network environment variables, or provision provider
credentials to force a pass. Preserve and classify any actual native-sandbox
or dependency failure first. The repository's verified rusty-v8 setup action
is available in its standard workflow if the cold runner requires those
original pinned artifacts; do not change the locked Rust dependency to avoid
that requirement.

## Short owned temporary directory

Use a short create-only private directory under `/tmp`, not a long checkout or
runner evidence path. The ROG plan uses `/tmp/h222d-obj4` with mode 0700.
Record the actual path. Its purpose is to keep real Unix socket paths below
the platform limit; it does not relax authority or sandbox policy. Put logs,
targets, and artifacts in separate task-owned directories. Do not reuse or
delete unrelated temporary directories.

## Standard execution and evidence

Keep the standard test command unchanged:

```text
just test -p codex-hepta-agentd --locked --retries 0 --cargo-profile dev-small
```

The root justfile sets the working directory to `codex-rs`, uses the existing
scoped nextest wrapper, and sets `NEXTEST_PROFILE=local`. Do not add a test
filter, `--all-features`, a skip list, or direct `cargo test`. The original
driver uses one Cargo build job and no incremental compilation; retain or
explicitly document any resource-only difference between hosts.

Capture stdout/stderr, elapsed wall time, child user/system CPU, maximum child
RSS, exit status, and a complete environment allowlist. The ROG wrapper saves
JUnit in a `finally` block on failures. This is needed because the original
driver's test-stage failure otherwise prevents its success-only JUnit copy.

The scoped nextest wrapper wrote JUnit under
`source/codex-rs/target/nextest/local/junit.xml`, despite a separate absolute
Cargo target directory. Also check the known shared-target and root-source
locations, but never accept a pre-existing report from a previous attempt.
Use a fresh source checkout and record the report identity. Archive logs and
source binding with an always-run artifact upload even when the job fails.

The JUnit success gate must require a positive testcase count, zero failure
or error nodes, and each required test name matching exactly one non-skipped,
non-failed testcase. The nine exact names are in `SOURCE_TEST_BINDING.json`.
They comprise the eight original required tests and the corrected existing
durable-owner-trust test. A command exit of zero without these conditions is
not a verified pass.

The prior default suite selected 331 tests across 23 binaries and separately
reported six ignored tests. Its JUnit had 331 testcases and zero skipped nodes.
Do not confuse absent default ignored tests with executed tests. The complete
six names and their source-declared reasons are in
`THIRD_GATE_OBSERVATIONS.json`. In particular, one is an ignored child-process
entrypoint that its separate passing parent invokes using `--ignored --exact`.

Only after a passing suite run the same scoped `just fix`, `just fmt`, and
`git diff --check`. Compare all final source bytes against the tested identity
and save the exact resulting diff. A formatting or lint stage must not silently
replace the candidate identity. Preserve a real test failure rather than
masking it with `continue-on-error` or a successful artifact-upload step.

## Separate CI lifecycle

The ROG read-only presence request has an uncertain outcome, but no Rust job
was launched after its third failed gate. A GitHub run is a new explicitly
recorded validation on a different owned runner, not a retry under a new H
identity. The parent controls any branch creation, workflow activation, and
publishing. Keep it restricted to the task branch with read-only contents
permission and no user secrets. Do not modify the existing aggregate gates.

The old mock-zero cause remains unresolved. If the corrected setup passes,
record that the failure did not recur under the combined corrected conditions;
that result alone does not isolate the old failure's cause.
