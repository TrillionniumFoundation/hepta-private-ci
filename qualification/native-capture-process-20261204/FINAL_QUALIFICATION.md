# Native capture, Decision admission and dense artifact qualification

This candidate provides an actual opt-in Agentd capture owner and actual Worker entrypoints. It composes on published `113391e5bb2a6e11f70c9f3fd8f470ab622f3acc`, which already contains the reconciled main/Cell/recovery tree and the 385-test Neuron durable training owner. It does not substitute successes from unrelated branches for one executable source graph.

Production capture remains disabled unless both the original Agentd descriptor and Worker capture configuration are explicitly supplied. See [OPERATIONS.md](OPERATIONS.md) for the actual inputs and owner contracts. The configuration carries existing signed claims and endpoint identities; it does not create a Generator, Observer, Replay grant, or model-update authority.

## Qualified source identities

| Stage | Local source commit | Exact input tree | Result |
| --- | --- | --- | --- |
| Full composition | `444b72a1947184c1250dbaa112cf790780e79927` | `54e6f3fef1c9ae233fc335e5417ce11f0d13b714` | 431 test executions passed; two actual product prerequisites built. |
| Narrow final correction | `7f7d88f20d56955c16ebd35790dc51aa56bd7385` | `c4335cb06662506ab46a753002eee630c2bc1036` | Five affected actual-process cases passed; actual Worker rebuilt. |

The second stage changes only `native_capture_preflight.rs`, `native_capture_process_server.rs`, and `tests/native_capture_run_incarnation_process.rs`. Its production change rejects an exact repeated preflight when the retained and fresh private run instances differ, and refuses an admission already expired at the post-read clock sampled under the admission-map lock. Its new actual-process case covers the private-instance retry distinction. The fresh deadline comparison was independently reviewed at its real retention point; no injected-clock experiment is claimed for that branch.

Every execution stage hashed all **11,727 tracked inputs** before and after its commands and required identical inventories. The final input manifest is 1,839,717 bytes, SHA-256 `bc646789e2f9f5af539af5b42e9ffd75ad0335aca0f0e7ae78daa4711cc05bb8`. The fourteen inherited Neuron training-owner source files remain byte-identical to published `113391e5`. Qualification documents and the evidence archive are added after these source freezes and are not described as compiler inputs from an earlier tree.

## Actual commands and results

All commands used Rust 1.96.0, `CARGO_BUILD_JOBS=2`, incremental compilation disabled and dev debug information disabled, under a single CPU quota and a 4 GiB process-memory ceiling. Commands stopped on failure. There was no second concurrent native build and no runtime-duration experiment.

| Exact-tree stage | Command scope | Executed result | Test runtime |
| --- | --- | --- | --- |
| `54e6f3` | `just test -p codex-hepta-neuron --locked --offline --test-threads 2` | 385 passed, 0 skipped | 9.491 s |
| `54e6f3` | Agentd library filter: `shared_terminal_runtime_tests::capture::`, `lane_b_runtime::tests::`, `dense_cell_head_model::time_tests::` | 22 passed, 242 excluded by filter | 15.400 s |
| `54e6f3` | Memory library filter `existing_read_only` | 3 passed, 295 excluded by filter | 1.011 s |
| `54e6f3` | Agentd integration targets `native_terminal_capture_process`, `native_capture_decision_process`, `native_capture_run_incarnation_process`, `dense_cell_head_owner` | 15 passed, 0 skipped | 28.958 s |
| `54e6f3` | Actual Worker CLI target | 4 passed, 0 skipped | 0.046 s |
| `54e6f3` | Existing local durability targets `native_terminal_capture_durable_driver`, `native_terminal_capture_durable_history` | 2 passed, 0 skipped | 7.788 s |
| `c4335c` | Actual capture, Decision and incarnation process targets | 5 passed, 0 skipped | 18.534 s |

The full, exact argument vectors, compilation time, stream sizes and hashes are in [FINAL_RESULTS.json](FINAL_RESULTS.json). The 431 first-stage executions and five follow-up executions are separately reported; the latter repeat four affected cases and add one new case. Unchanged Neuron and dense-owner cases were not rerun merely to increase counts.

`cargo build -p codex-hepta-infer-worker-host --bin hepta-infer-worker --locked --offline` built the real Worker prerequisite. `cargo build -p codex-cli --bin codex --locked --offline` built the real standalone Codex prerequisite used by the existing local durability tests. Test execution itself used the repository's `just test` wrapper throughout.

Scoped `just fix` completed successfully. It offered changes to two inherited files unrelated to this slice; their exact machine-generated diff is retained, and those two files were restored byte-for-byte. `just fmt` then completed. The initial formatting attempt failed because the desktop checkout had an unborn `HEAD`; its original failure is retained. Recovery created an explicitly labeled local main-tree formatting baseline, not a claimed upstream commit, before formatting the candidate. No dependency or Cargo lockfile changes were required.

## What the real processes demonstrated

The tests execute actual Agentd and Worker binaries with a local mock provider and explicitly provisioned qualification identities. These identities are test authorities, not deployed user credentials.

The capture process test observes default opt-out, invalid trust/source/signature refusal before provider dispatch, independently signed terminal capture, cold read-only history recovery, and a lost commit reply resolved through the exact original intent. Two concurrent legitimate runs use distinct real effect issuers and nonce-owner domains; the same capture owner serializes preparation through commit and appends each result once. Live source revocation after the Observer response prevents a new Outcome while preserving the physical result. Historical readback after revocation remains a past fact and grants no new use.

The Decision process test begins with seven seeded Decisions, then obtains an additional real run and submits its complete original Generator-signed Decision through the actual Worker command. The candidate Decision is not preinserted by the fixture. Rejected signature, source, predecessor, deadline, generation, revision, context and snapshot claims add no row. A lost admission reply is resolved by querying the original signed Decision and predecessor; it is not a new admission, re-signature or provider dispatch. Two newly admitted Decisions lead to two captured Outcomes; the resulting eleven records are seven originals, two new Decisions and two new Outcomes.

The incarnation tests distinguish a witnessed Decision for a different actual snapshot, a Prepared value crossing release and identical run recreation, and an exact repeated preflight crossing that same replacement. The last case first proves same-instance idempotency. After actual release/recreation with identical exported run facts, two exact retries are refused without replacing the retained slot. The actual Worker then encounters the original operation's refusal; provider and Observer counts remain zero and the seven-row ledger is unchanged.

The Memory tests exercise original SQLite no-CREATE open, original schema validation, read-only enforcement and current Replay grant/revocation readback. A missing ledger/witness or missing source is not repaired with a silently bootstrapped empty history.

The dense owner tests exercise actual signed ordinary artifact registration and cold numeric loading, exact parent/candidate bytes, paired source interpretation, real shared-feature generation, declared dataset withdrawal and current Replay revocation. A dedicated library test reads the actual signed CURRENT files and distinguishes the old clock sample from a fresh post-I/O sample across five expiry windows, with zero numeric entry on refusal. This loader does not grant model-update or adoption authority.

## Preserved owner and recovery boundaries

Prepared values and private run-instance pins remain server-side. A preflight receipt is not a commit authorization cache. Commit rechecks the original source, current run identity, original Observer verifier, deadlines and the sole learning writer. The original Generator Decision is never re-signed, rebased, or manufactured by preflight.

The learning writer is unique; capture-only composition does not add a second ledger writer. The original Memory Replay purpose and consumer remain exact. Same-UID checks constrain transport access and do not replace the Generator, Observer, Memory or model authority checks. Frozen bootstrap trust has an explicit earliest expiry; this candidate does not pretend that rehashing a file implements linearized live trust rotation.

Unknown provider results never authorize another provider dispatch. Unknown append replies use the exact original signed operation for history. An acknowledged or physically committed but unacknowledged record remains a durable fact even if post-append source admission has changed.

## Limits that remain explicit

This is Linux native qualification. The protected Decision command's file/parent-directory durability path is explicitly Linux-scoped. Equivalent behavior on every Unix platform is not claimed. Existing path contracts assume the original controlled directories and cooperative owner locking; they do not claim resistance to arbitrary same-privilege filesystem replacement.

The fair one-permit preparation lane serializes Observer waiting and terminal commit for one capture owner. Its throughput is therefore bounded by that serialized signing/commit interval. Separate actual effect issuers are needed for concurrent Workers; splitting one issuer identity across state directories is not a concurrency mechanism.

The current capture row records a signed terminal observation and commitments, not a complete prompt/tool trajectory or dense training batch. [TRACE_SOURCE_OWNER_AUDIT.md](TRACE_SOURCE_OWNER_AUDIT.md) identifies the original physical output journal and the optional raw-turn owner that the actual binary does not yet attach. It also explains why this ephemeral profile does not produce ordinary persisted session rollouts. No raw-source storage or model-update authority is silently added by this candidate.

There is no claim here of real-user production enrollment, comprehensive external-agent trace capture, global cross-user permission, useful-work economics, autonomous circuit formation, or a foundation model combining other models' strengths. These tests qualify the stated executable owner boundaries and numeric loading, with original failure evidence retained.

## Evidence archive

`final-native-evidence.tar.xz` is 562,192 bytes with SHA-256 `3116bfcf783a464c64c3c20e4af1970bc600d2979d37292595d8d949a0b8fec2`. It contains both frozen-source stages, exact command receipts, complete stdout/stderr, before/after inventories, scoped fix/format records, the original unborn-HEAD formatting failure, and native process exit records. Every archived command stream was checked against its receipt hash after download. The single exact archive path is listed in the repository's blob-size allowlist.

The earlier socket-contract and missing-Codex-prerequisite failures remain in the original stage archives and [README.md](README.md). They are retained as earlier-stage evidence and are not substituted for the final source qualifications.
