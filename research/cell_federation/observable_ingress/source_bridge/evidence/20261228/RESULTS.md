# Sealed observed text to the existing production Provisional source owner

## Result and scope

The source bridge is implemented and exercised through actual loopback HMI capture, the existing recovered Agentd writer, the production cognitive mutation/outbox, and physical CognitiveStore readback. It preserves the complete observed-text envelope as an Active, Provisional Memory entry with an empty knowledge-graph fact set. Generated text is not promoted to verified factual knowledge.

The original full scoped Agentd command ended with **351 passed, one failed and six nextest ignored tests**. The failure was C03, whose fixture attempted released-owner recovery with the old fencing token. Both stock failed attempts remain original. A separate, pre-reviewed C03-only successor control then passed once using the existing fencing rules and a new explicit test grant. The original 351 passing tests were not rerun. These results do not constitute a new 352-pass full-suite invocation.

Required scoped fix and fmt subsequently completed successfully; their two-path, 12-changed-line delta is retained. No test was run after style. The dependency gate remains open: the isolated ordinary Bazel mod-deps command naturally exited 37 after the original V8 archive download ended with Premature EOF. Its own server shutdown succeeded. That failure is not reported as a passed lock gate.

| Source purpose | Commit |
|---|---|
| HMI integration base | 9d64b15d77ce175ac11ad34b7c06c9a5531b4be1 |
| Original full gate | d1dfc32a41fa09457ea04cff836a97821605c89d |
| Separate C03 gate | e6c740b456490a04d4a60b9b6505fa232c29094a |
| Final Rust source after style | c0f93e857306f99f41a7ec0844c287f901c87a31 |

FINAL_SOURCE_BINDING_V1.json binds all 1,275 final actual source/config files to their Git blobs and retained snapshots. Publication readback rechecks these bytes and keeps the tested identities distinct from the final style commit.

## Existing owner path

The new production module is codex-rs/hepta-agentd/src/observed_text_ingress.rs. AgentdObservedTextIngressV1 binds the selected ProductionDurableWriter host, current consumer access and expected HMI composition. The caller must supply the actual authenticated owner/HMI association. Equality of principal/device/generation fields alone is not authentication.

The input is the existing sealed HmiObservedTextTurnV1 produced by HmiRequests. It contains the exact submitted visible text, final assistant items, output text and original provenance. No public JSON constructor turns recovered data into a new sealed observation. The bridge does not invent hidden reasoning, full prompts, provider propensity, reward labels or verified truth.

Preparation observes the host time once and builds a complete versioned source envelope. Original origin identity determines the event key; content and provenance have separate bindings. The full encoded envelope, including provenance and all text, must fit 65,536 bytes. Oversized content is rejected without truncation. Original payload digest, content, query and timestamp stay bound to the consume-once prepared mutation.

The write uses the existing sealed production cognitive mutation with Active lifecycle, Provisional verification and an empty KG projection. The existing writer verifier remains live at the owner boundary. The durable source event-key/idempotency checks decide duplicates and conflicts; no alternate writable-store fallback is introduced.

Cold recovery accepts the original untrusted historical query coordinates and reconciles them through the current owner. It does not reconstruct a sealed HMI value or resubmit a mutation. An absent result is not evidence that an earlier uncertain write never began, and absence does not authorize an automatic new write.

Replay remains a separate current source-use grant with its existing Verified requirement. A stored Provisional answer is not automatically eligible for Replay, training, evaluation, reward or serving adoption.

## Actual finite controls

| Control | Actual result and limit |
|---|---|
| C01 | Real HMI socket capture, sealed preparation, existing writer commit and original source/Memory readback; complete content and original host timestamp, Active/Provisional, empty projection. |
| C02 | Known successful ACK is discarded, then the original query is read twice with unchanged source cut. This is historical read recovery after known success, not an uncertain crash or cancellation experiment. |
| C03 original | Released-owner fixture reused the old fencing token for successor generation; both stock attempts failed at the actual production rule. No successful completion marker was fabricated. |
| C03 successor | Actual writer release/store close; stale-cut refusal; old-token reuse refusal; explicit test successor grant/token with newer owner epoch; physical recovered successor; original generation-one result read without reingestion. |
| C04 | Prepare and drop without dispatch, then read the absent original query twice. No retry is authorized by absence. |
| C05 | Two same-origin prepared operations race through the actual unique writer; one commit and one refusal preserve one durable result. |
| C06 | Two real HMI connections produce one logical origin with different output bytes. Original content persists and conflicting content is refused. |
| C07 | Wrong owner access and expected HMI composition mismatch produce typed refusals. This verifies binding, not an authentication service. |
| C08 | A 73,564-byte encoded envelope is refused against the 65,536-byte limit; no truncation. |
| C09 | Revocation after preparation rejects commit and read. Restoring the synthetic fixture verifier permits observing absence without retrying the write. |
| C10 | Existing Replay grant refuses the Provisional entry; no promotion or automatic training grant. |
| C11 | Released writer refuses the prepared commit. The real release journal transition is retained rather than claiming every store byte stayed unchanged. |

The ten successful original markers and the separate C03 marker each record zero provider/model calls and no real-user authorization. Those fixture fields do not measure all internal work in the legacy tests. Missing completion markers from the two failed C03 attempts do not imply zero partial work; complete command logs and costs remain retained.

## C03 lifecycle correction

The original production checks were correct: a released generation cannot reuse a fencing token, and its successor must advance the authority/owner ordering. Only C03's test body changed. Shared fixture and production fencing/token logic remained unchanged.

The corrected control first retains actual stale-cut and old-token refusals. It then supplies a separately named synthetic grant/token, retains the same owner and authority epoch 13, and advances owner epoch 17 to 18. Its strict verifier checks the complete successor authority association and rejects the old one. The expiry remains the original 1798473559 Unix seconds; it is not refreshed.

The control records actual predecessor and distinct successor store paths, release/close times, both refused recovery attempts, physical activation/recovery time and historical-read time. It reads the original generation-one query, source bytes, timestamp and write digest under the recovered owner. Final read leaves the current cut unchanged. This is same-process physical teardown/recovery evidence, without OS-crash, power-loss or distributed-lease qualification.

## Original failure and skip history

The first CLI build succeeded. V1 scoped test compilation failed because original docs/modules include inputs were absent from the sparse checkout; zero tests ran. V2 compilation exposed a test-trace Digest32 serialization error; zero tests ran. Original build inputs were materialized from the same source and the trace used its existing string representation before V3. Both original failures and the successful V1 CLI binary remain.

V3 built its exact CLI and ran the failed full scoped gate. The old C03 fixture's stock retry remains a second actual failed attempt. V5 explicitly reused the bound original V3 CLI prerequisite and retained its own new unit-test executable. No CLI identity was silently reassigned.

Six original ignored registrations remain named and source-bound in SIX_ORIGINAL_SKIPS_READBACK.json:

| Registered ignored test | Original reason |
|---|---|
| cognitive_product_e2e::real_agentd_external_gpt53_spark_read_only_smoke | Explicit external provider authentication input is required. |
| cognitive_product_e2e::real_agentd_loopback_provider_read_only_smoke | Explicit local provider base URL and model are required. |
| cognitive_product_e2e::real_agentd_remember_recall_correct_and_forget_revalidate_physical_sends | The qualification-cognitive-write feature is required; local-development keeps these writes disabled. |
| cognitive_product_e2e::two_real_agentd_app_servers_never_cross_recall | The qualification-cognitive-write feature is required; default/local binary keeps cognitive writes disabled. |
| optional_module_restart::optional_module_process_entrypoint | Subprocess entrypoint invoked by the parent regression with exact arguments. |
| terminal_cell_owner::durable_owner_history_and_concurrent_training_profile | Explicit local-host history/concurrent-training profile, not an SLO. |

The ignored subprocess entrypoint can be invoked by its parent regression; a direct SKIP does not prove it never executes. Original JUnit has 352 cases and zero skipped entries, because nextest's six ignored registrations are separate. The targeted command's 357 filtered/ignored skips are also separate from those six original ignores.

## Actual command costs

These are original owned command measurements, not phase estimates or a training-speed comparison. CPU columns are kernel wait4 user/system seconds for the owned command. Isolated Bazel's detached server CPU is not measured by its client wait4 receipt. Nested C03 wall intervals cannot be summed into independent model cost.

| Original invocation | Child exit | Wall seconds | User CPU seconds | System CPU seconds |
|---|---:|---:|---:|---:|
| preformat-v1 | 0 | 1.551510416 | 0.360661 | 0.38409299999999996 |
| build-cli-v1 | 0 | 378.458230417 | 862.267173 | 204.752292 |
| gate-v1 | 101 | 199.476808209 | 460.520667 | 65.109622 |
| gate-v2 | 101 | 135.779697750 | 194.937498 | 40.680326 |
| build-cli-v3 | 0 | 388.728991000 | 654.705504 | 240.786257 |
| gate-v3 | 100 | 389.609603041 | 694.231004 | 173.598079 |
| bazel-v1 | 2 | 2385.945180583 | 0.9868699999999999 | 1.048116 |
| bazel-v2 | 2 | 2.578105458 | 0.033125 | 0.030832 |
| bazel-isolated-v3 | 37 | 2821.458276209 | 0.993521 | 0.808028 |
| gate-c03-v5 | 0 | 623.532068708 | 902.272712 | 313.67325 |
| fix-v5 | 0 | 307.729308792 | 388.600026 | 291.811227 |
| fmt-v5 | 0 | 0.479759292 | 0.209665 | 0.26298099999999996 |
| isolated-owned-bazel-shutdown | 0 | 0.557584917 | 0.015896999999999998 | 0.020426 |

All preparation, snapshot, dependency, collection and publication records remain in the full package. This selected table does not imply that metadata, tooling or other network work was free.

The fix launch first returned a tool timeout without a job identifier. Reconciliation used the exact same idempotency key and retained both responses and the single observed successful fix process. The receipt reports reused:false; no explanation of the first timeout or reuse of an unseen job is invented.

A later read-only publication metadata script looked for FAILED_GATE_PRESERVATION_V1.json one directory too high and raised FileNotFoundError. Its complete stdout/stderr are retained under metadata-discovery. The actual gate-v3 file was then read. That was a reader failure with no source mutation, build, test or model replay.

The first publication analyzer also refused its result: it counted all three raw TRY/FAIL display lines as three attempts. The original nextest log has two attempts before its single Summary and an exact repeated display of TRY 2 FAIL after Summary. V2 retains all three full byte-bound lines, identifies the two actual pre-summary attempts, and records the final repetition separately. V1 source, its accepted:false finish, complete stdout and exception are retained. This correction only reads original files; it does not rerun a test.

V2 then stopped on its SKIP-name matcher: retained metadata names an integration test as binary::function, while the original status line separates the binary name and function with a space. V3 uses that exact registered mapping, binds each full raw line and its original line number, and requires one pre-summary SKIP plus one byte-identical post-summary display for each of the six ignores. The V2 accepted:false result and stdout remain original. Neither reader failure is a new test failure or a test replay.

## Dependency gate and original bytes

Both earlier Bazel attempts remain failed. The isolated run used the ordinary Bazel 9.0 recipe and private output/repository/contents caches. It did not alter pinned versions, checksums, registries or validation. It naturally ended with V8 Premature EOF after approximately 2,821.458 seconds of client wall time. Own-server shutdown succeeded, and that isolated run changed no source/lock bytes. Partial downloads are not represented as complete pinned archives.

Final style changes are two poison-error closure simplifications in compaction_checkpoint_host.rs and wrapping of two C03 fencing-digest assertions. POST_TEST_STYLE.patch and separate fix/fmt deltas retain these exact edits. Final style has no new test evidence.

All four original binaries remain: two 609,984,584-byte CLI builds, the 152,035,376-byte failed-gate unit executable and the 152,031,616-byte C03 unit executable. Compression is a storage transformation; it does not delete, execute or alter originals. Full member manifest and streamed archive readback accompany any later Library upload or transport split.

## Remaining work for the larger objective

This closes a concrete visible-text-to-current-owner Provisional source-ingestion seam and its finite lifecycle controls. Actual owner/authentication composition, independently justified labels or outcomes, verified Replay eligibility, utility qualification and subsequent serving use still need their own existing-owner integration and evidence. This package does not install a normal production provider or establish chain reward, decentralized learning or foundation-model utility. The failed Bazel dependency gate remains an explicit release limitation.
