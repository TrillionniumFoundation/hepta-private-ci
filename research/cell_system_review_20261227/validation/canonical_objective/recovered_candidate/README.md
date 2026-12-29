# Objective handoff, durable deadline, and Prompt owner candidate

This package is a reviewable candidate and a record of failed validation. It is
not a passing Rust gate, an activated production provider, or an RSI result.

## Exact source

The original production baseline is
`9f1ae4287ce04762858634d5551618aa94c6cfb4`. The new complete 17-file patch is
`patch-runtimefix-3bbfb27ed261.patch` (75,606 bytes), SHA256
`3bbfb27ed2617242f9e89b468f1a9a12e11c1aeaa1c533067aa2117dd9e0781c`.
The source archive contains those 17 exact changed files, not a complete
buildable workspace. Original workspace manifests and lockfiles must come from
the pinned repository baseline.

The only change from the already compiled c8 candidate is the two-line fixture
patch `expired-admission-fixture-v1.patch`: the expired durable record's
`observed_at_unix_micros` is set to `(now_ms - 1) * 1000`, using checked
subtraction. Its objective deadline remains `now_ms * 1000`. Production code,
the rejection assertions, real AuthBus verification, and WAL validation are
unchanged. The parent independently read and approved this source change.

The fixture originally had `observed_at == deadline`. The real WAL validator
correctly rejected that invalid interval before the intended expired-objective
guard. This correction makes the test reach the intended guard without relaxing
the WAL contract.

## Recovery and validation binding

Ten pre-existing files were fetched from exact GitHub baseline blobs. Their raw
Git blob IDs were recomputed before materialization. Seven new files came from
the preserved first failed-gate patch. Recovery reproduced both the original
bd3 complete patch SHA and the corrected c8 complete patch SHA before making the
separate fixture change. See `PINNED_BASELINE_BLOBS.json`,
`RECOVERY_PREPARED.json`, and `SOURCE_TEST_BINDING.json`.

| Candidate | Actual result |
| --- | --- |
| bd3bdb55... | Standard test command failed during compilation: two undeclared `pretty_assertions` imports. Zero tests ran. |
| a2bdb5ad... | The first attempted import correction incorrectly removed `AuthorityPosture`; compilation failed. Zero tests ran. |
| c8f88207... | Compiled. Nextest selected 331 tests across 23 binaries: 296 passed, 35 failed. Six original default ignored cases were separate. |
| 3bbfb27e... | Exact source recovered; fixture source review and `git diff --check` completed. No Rust revalidation has run. |

The third run's 35 failures were classified as 30 explicit Unix socket
`SUN_LEN` errors, three missing real `codex` executable errors, the invalid
expired fixture above, and one unresolved mock that expected one provider
request but received zero. The cause of the last failure is not established.

`THIRD_GATE_OBSERVATIONS.json` records the eight required regression outcomes
retained in the session and lists the six original ignored tests separately.
The six ignored cases are absent from the 331-case JUnit. They are not passing
tests, and the JUnit's zero skipped nodes does not mean that they ran.

The complete third-run raw archive, supplemental archive, and JUnit still
reside on offline ROG. Their exact paths, sizes, and SHA256 identities are
included. They could not be copied into this package. Retained tool responses
and the parsed failure-capture observation are included and are labelled as
such. They do not substitute for the missing raw artifacts.

## Next standard gate

The ROG driver prepares a fresh source tree from the original verified source
archive, applies the frozen candidate, and reuses only the original owned Cargo
target. A short create-only private `TMPDIR=/tmp/h222d-obj4` addresses the
observed Unix socket path limit. Before the standard test command it builds
the genuine original workspace CLI:

```text
cargo build --locked --profile dev-small -p codex-cli --bin codex
just test -p codex-hepta-agentd --locked --retries 0 --cargo-profile dev-small
just fix -p codex-hepta-agentd --locked --profile dev-small
just fmt
git diff --check
```

The Cargo build runs in `source/codex-rs`; the root justfile selects that same
working directory for its recipes. No manifests, lockfiles, network flags,
sandbox flags, credentials, assertions, or default ignored attributes change.
The nine mandatory regression names are the original eight plus the corrected
existing durable-owner-trust regression.

`remote_validate_v1.py` is the original standard driver, unchanged.
`remote_validate_runtime_resume_v1.py` adds the explicit CLI prerequisite,
short temporary directory, prior-failure binding, and JUnit capture on failure.
`prepare_runtimefix_v2.py` independently reconstructs the fixture candidate on
ROG, must obtain the exact 3bb patch SHA, and reparses the original third-run
JUnit. These new scripts passed Python syntax parsing locally; they have not
executed a Rust validation job.

The connector's tunnel went offline during a create-only wrapper upload. Its
write outcome remains unknown. An ensuing read-only presence job also timed
out before a job ID was returned. `H_OFFLINE_LIFECYCLE.json` preserves the
original idempotency key and the required reconciliation sequence. No new Rust
job was started. Do not submit a replacement job under another key while an
original execution is uncertain.

For a GitHub runner, use the separate host-porting guidance in
`GITHUB_GATE_GUIDANCE.md`; the ROG wrapper has intentionally fixed task paths
and is not a portable CI executable as supplied.

## Scope and remaining gates

The candidate hands host-admitted objective material to the canonical input
provider, rejects substituted material before the runner, preserves real
owner/authority/publication checks, caps admission by the durable deadline, and
exposes the original Prompt owner through the same shared owner state. It does
not install a complete production canonical provider.

The separate provider-budget v3 patch remains a later candidate. It is not
bundled into these 17 files. Its original frozen SHA is
`bf964a4cc337dc61d50f8adaf1ca2e4993473e174489ea29562614045c3b8a27`.
Only after this gate passes should that patch be apply-checked against the
actual final tested predecessor and validated serially using the warm target.
Helper/receipt tests must not be described as an actual runs-mutex deadline
crossing regression. A separate such regression is under review.

Already-running synchronous owner work cannot be forcibly stopped by aborting
a `spawn_blocking` wait. Deadline claims remain limited to bounded waiting,
expired-admission rejection, and deadline caps. If fix/fmt changes source bytes,
retain both the tested and final identities and review the actual difference
before attributing test results to final production bytes.

