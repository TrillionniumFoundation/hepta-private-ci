# Typed retrieval V3 → original Outcome sink

## Result and source identity

This change closes one specific integration gap: a completed original native retrieval turn can be explicitly observed through a typed V3 binding and submitted to the original AgentD learning sink. The successful physical test uses the actual CLI, worker, App Server, FinalUse and SQLite owners, issues one controlled Responses request, appends one **Censored / None** Outcome, and recovers that original result without replaying the model call or appending a second Outcome.

- Source base: `18e2911c183741c4e47b5ee1a1d3a1f06731defe`.
- Final source commit: `4471850cde33df73ceaff0a3fc1c36126840c0d9`.
- Final source tree: `50e64d611b3839b841d3d02af032461cf791c34a`.
- Branch: `fix/hepta-typed-retrieval-outcome-a705-20270102`.
- Final source comprises 30 files. The eight reviewable source commits are recorded in the evidence archive under `source-commits-018/`. Qualification applies to their complete final combination; intermediate commits do not have independent native qualification.
- Normal Git push and an exact `ls-remote` readback succeeded. Full remote source bytes and Git blob identities are checked in `REMOTE_SOURCE_READBACK.json`.

The final 867-test AgentD qualification ran on frozen pre-format revision 010. Earlier core and worker results are reported separately below and within the scope-membership boundary in QUALIFICATION_SUMMARY.json. Normal scoped `just fix` changed none of the 30 source files. Normal `just fmt` subsequently changed formatting in 19 files; the complete before/after diff and independent review are preserved. There was **no test rerun after fix/fmt**, following the repository instructions. `SOURCE_MANIFEST.json` records both qualified and published bytes for each file.

## What was connected

### Original assignment and original authority

The V3 record retains the complete original `WireRetrievalCommitObservationV2` rather than translating a stable operation key into a legacy publication selector. It admits only an original committed assignment with its witness acknowledgement. It binds the physical record, original intent, prepared dispatch, exchange, native request, owner context, additional context, actual TurnStart payload and the relevant dispatch/Started/terminal revisions.

The adapter request digest and the TurnStart payload digest belong to different domains and are checked separately. The original cognitive owner is read for the exact row, episode and complete assignment. Current eligibility, witness and original Memory/run/Decision authority are rechecked. There is no second writer, implicit signer, fresh grant inferred from historical state, or change to existing V1 authorization.

The original learning owner verifies the opaque owner identity and current signatures before using its existing sink CAS. The cross-owner reads before and after append are **not a multi-store atomic transaction**. If admission changes after a real append, the result retains that actual acknowledgement as `AdmissionChanged`; it does not pretend that the append was rolled back.

Principal code:

- `codex-rs/hepta-agentd/src/native_typed_retrieval_protocol.rs`: bounded canonical V3 encoding, complete typed binding and validation.
- `codex-rs/hepta-agentd/src/native_typed_retrieval_capture.rs`: original-owner prepare, append and admission checks.
- `codex-rs/hepta-agentd/src/native_typed_retrieval_tests.rs`: six owner regressions for distinct request/assignment/history/unknown state, signed-claim changes, real source revocation, witness failure, one Outcome and cancellation.

### Post-terminal Observer path

`AppServerModelDriver::capture_native_typed_retrieval_terminal_v3` uses the original prepared acknowledgement, intent, exchange, journal StartedReleased record and opaque ObservedReady value. The explicit call requires an initial, successful, uncancelled physical turn and the exact original turn payload. It does not reserve another turn, call retrieval again, issue another model request or convert a replay into a new observation.

The core derives the prepared dispatch revision from the existing Prepare event without changing the journal's serialized format. The Observer keeps its outer transport schema at version 1 and carries a bounded canonical UTF-8 V3 binding. It rechecks the actual original `TurnStartParams` owner, context and additional-context bindings before invoking the explicitly supplied signing authority. The new authority method rejects by default. Existing V1 behavior and the old V2 listener refusal remain intact.

Principal code:

- `codex-rs/hepta-infer-worker-host/src/native_typed_retrieval_learning.rs`: explicit driver entry and original capture reconciliation.
- `codex-rs/hepta-infer-worker-host/src/native_typed_retrieval_observer_wire.rs`: bounded typed wire request.
- `codex-rs/hepta-infer-worker-host/src/native_terminal_observer_server.rs`: original transport identity and explicit authority dispatch.
- `codex-rs/hepta-infer-core/src/native_retrieval_delivery_journal.rs`: original prepared dispatch revision.

### Historical reconciliation

When the original response is already retained, the tested cold recovery is byte-for-byte read-only over the relevant journals. If an existing attempt lacks its saved response, the existing recovery path may Query that original attempt and record its original response in the local capture journal. Historical reconciliation therefore does **not** mean that every recovery performs zero local writes. It never creates a new Submit or a new Outcome append.

## Actual native qualification

The rows below are separate original invocations. They are not one synthetic full-workspace run, and a successful scoped step does not turn its failing parent invocation into a pass.

| Invocation and scope | Actual result | Original evidence |
| --- | --- | --- |
| Native 010, full `codex-hepta-infer-core` | 209 passed, 1 skipped; 16.590 s test summary | `native-010-full/full-codex-hepta-infer-core.stderr.log`; the later worker step failed |
| Native 012, full `codex-hepta-infer-worker-host` | 235 passed, 1 skipped, 0 flaky; 52.214 s | `native-012-worker-agentd/full-codex-hepta-infer-worker-host.stderr.log`; the later AgentD step failed |
| Native 014, original three remaining AgentD failures | 3 passed, 786 filtered/skipped, 0 flaky; 25.794 s | `native-014-agentd/original-three-agentd-failures.stderr.log` |
| Native 014, full `codex-hepta-agentd` | **867 passed, 34 skipped, 0 flaky**; 531.156 s | `native-014-agentd/full-codex-hepta-agentd.stderr.log` |
| Native 007, original owner/capture filter | 54 passed, 735 filtered/skipped; 17.911 s | `native-007-owner/test.stderr.log` |
| Native 009, two real physical integration tests | 2 passed, **both flaky under the original automatic retries**; 21.782 s | `native-009-physical/physical-tests.stderr.log`; first failures remain in that log |

The final AgentD invocation includes the new physical test `original_typed_turn_captures_one_censored_outcome_and_cold_history_never_reappends`. Its source is `codex-rs/hepta-agentd/tests/native_typed_retrieval_outcome.rs`. It covers default-off behavior, cancellation before an attempt, explicit replay authority, forged actual payload rejection, source MemoryReplay revocation, loss of the opaque observation, the exact original acknowledgement, and cold reconciliation with no extra model request, owner-context read, signing or Outcome append.

The physical Responses stream is a controlled SSE fixture, and signing keys are test fixtures. The result is an execution/authority/idempotence qualification. It is not an empirical model-quality or useful-work benchmark.

Native 014 preserves identical source, AGENTS, qualification-input and actual CLI/worker bytes before and after the run:

| Actual runtime artifact | SHA-256 |
| --- | --- |
| `codex` | `e85651eb9dc6ccec6d737061aca64bc9a70836858671aa3b91c0328d511ef1a2` |
| `hepta-infer-worker` | `6953ac375824d84b27a62eec0e50d759c2b438efab6bd562976a1abfc19292f9` |

The runner first builds the ordinary CLI and the worker's test graph, identifies actual non-test bin artifacts from Cargo's JSON output using the package, manifest, target kind/name/source and canonical path, binds the existing runtime environment variables, and then invokes the repository's ordinary `just test`. It hashes the actual artifacts again around execution. An earlier narrow-graph build allowed a test build to replace the worker at the same pathname; Native 010's `runtime_bytes_unchanged=false` is retained, and its physical/runtime claim is not transferred to the later qualified run.

The final run used CPU quota 800%, 16 GiB memory, nice 10, two Cargo build jobs and one test thread. It used a short private scratch root and the qualified socket root. The original production assertions, deadlines, retries, environment-clearing behavior and authority boundaries were preserved. Shared-host I/O pressure and hot-cache observations are diagnostic context, not an isolated performance experiment.

The 34/1/1 default skipped tests are not counted as passed. The default log does not enumerate every skipped name, so this report does not reconstruct an exact skip list from unexecuted code. In particular, two ignored PEN cold-reopen/revocation tests require a separate explicit invocation; this qualification does not cover them.

## Failures and corrections retained

Every native and tooling directory listed here is retained in `evidence-originals.tar.gz`, including stdout, stderr, receipts and saved runner/source snapshots where originally recorded.

| Attempt | Actual outcome and subsequent correction |
| --- | --- |
| Native 001 | Build exit 101: sparse checkout omitted `hia/cargo_build.rs`. |
| Native 002 | Build exit 101: compiler temporary storage quota. A private same-filesystem temporary root was prepared. |
| Native 003 | Build exit 101: sparse checkout omitted `docs/modules/MODULES.json`. |
| Native 004 | Build exit 101: nested V1 decode error type was not mapped to the shared runtime error. The source mapping was corrected. |
| Native 005 | Exit 4: the wrong filter selected zero tests; 789 skipped. This is not a passing test run. |
| Native 006 | 53 passed, 1 failed. The original history child fixture used exhausted `/tmp`; the existing qualified private root was used while preserving the child behavior and assertions. |
| Native 007 | Corrected owner filter: 54 passed. |
| Native 008 | Build exit 101: the integration test called a private Observer helper. It was changed to exercise the bounded public Unix wire instead of widening the production API. |
| Native 009 | Two physical tests passed after their original automatic retries; both remain recorded as flaky. |
| Native 010 | Core passed; worker 232 passed / 3 failed / 1 skipped. Fixture roots, a cleared child TMPDIR and the separately required native-capture socket variable were missing. The worker binary also changed during the narrower build/test graph. |
| Native 011 | Exit 2 before tests: the attempted `--no-run` conflicted with the normal wrapper's `--no-fail-fast`. The redundant preparation call was removed; the normal wrapper was preserved. |
| Native 012 | Worker 235 passed; AgentD 864 passed, 2 failed, 1 timed out, 34 skipped, 5 flaky. Canonical generation and cancellation missed original time windows; the credit child hid its stderr. |
| Native 013 | The unchanged credit assertion failed again. Added failure diagnostics exposed `QuotaExceeded` from the cleared child's default temporary root. |
| Native 014 | After passing the existing private root as both child TMPDIR and `HEPTA_TEST_SOCKET_TMPDIR`, the original three failures and full 867 AgentD tests passed without changing the assertions or time windows. |
| Tooling 015 | Scoped `just fix` passed and changed no source. `just fmt` completed Rust formatting, then failed because the original sparse checkout lacked `tools/buildifier`. |
| Tooling 016 | Ordinary sparse restoration failed with Git RPC/connection reset, exit 128; source unchanged. |
| Tooling 017 | The exact original `tools/buildifier` blob and mode were verified against the source HEAD and restored. The original `just fmt` passed; no additional source bytes changed. |

One earlier Native 014 launch had an uncertain outcome. The original job `1a2d6834d51-2493-1e62` was fenced using the runtime's explicit retirement operation before a distinct replacement was launched. The immutable recovery record says **historical execution outcome unknown** and **future original launch fenced**. It does not say the old job never executed or that prior business effects were reverted. The actual qualified replacement is job `1a2d685a81e-2493-1e8c`; its create-only output directory, original runner and recovery record are preserved.

The existing canonical runtime fixture correction is an explicit dependency from root's published runtime work: file `objective_memory_canonical_runtime.rs`, SHA-256 `3c85435df5715ba9e2030cefc07451ed293893a1d58448cdacfddc642e9334d4`, published source `97cd4944c7e0deeb2426822fd5a80d467c027def` / PR #8964. This change uses the actual `cargo_bin("codex")` runtime. Root's separate 816-test result is not substituted for this branch's 867-test result.

## Evidence contents and independent review

- `SOURCE_MANIFEST.json` identifies the base, qualified revision, final bytes, Git blobs and formatting relationship for all 30 files.
- `EVIDENCE_MANIFEST.json` lists every archived original path, byte length and SHA-256, plus the archive identity and exact source commit.
- `QUALIFICATION_SUMMARY.json` records the separate successful scopes, their parent invocation outcomes, source membership and explicit limits.
- `REMOTE_SOURCE_READBACK.json` records the full GitHub source readback and byte/Git-blob comparison.
- `evidence-originals.tar.gz` retains the original selected logs, receipts, revision snapshots, complete formatting diff, source staging/publication records and independent reviews.

Independent source reviews are included verbatim. The final formatting review is `TYPED_FINAL_TOOLING_REVIEW_017.json`, SHA-256 `605da553355ecbae83b6a0954e3e959fb5568e5bf20e9575794bef14c4f59374`. The reviewer read the complete 2,265-line tooling diff and rehashed all 30 before/after/final source files. Its conclusion is a source-review conclusion; the reviewer did not execute these native tests.

The archive excludes build caches, runtime executables, downloaded wheels, private qualification payloads and unrelated peer-task files. The qualification preparation receipt retains the six source identities, exact input digest and the original seven valid/two invalid fixture checks. A finite credential-pattern scan over selected publication bytes found no matches; this is not a proof that every possible secret format is detectable. No Windows raw BEP or credential-bearing artifact is included.

## Remaining boundary

This patch does **not** make V3 observations automatically eligible for the retained dataset/training-task bridge. `retained_retrieval_outcome_relation` in `native_retrieval_durable_learning.rs` still accepts the pre-existing V2 relation. A future bridge must validate the V3 binding against the original physical record and current authority without synthesizing a fresh historical grant.

No new model weights were trained, loaded or adopted by this change. The censored Outcome does not award usefulness, PoUW credit or a positive reward. Revocation checks do not implement unlearning of previously trained weights. This patch provides neither a distributed convergence proof nor a general replacement for backpropagation.

Current-main integration, ordinary repository CI, any later cohort merge, ignored PEN tests and future training/adoption work require their own exact source identities and execution evidence. This branch's scoped Linux native qualification is not a whole-workspace, Windows, HIA-native or production foundation-model qualification.
