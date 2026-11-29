# Queue settlement synchronization and Guardian failure output

## Source and change

This change is prepared on PR #7410 commit `f6b26ad29bd6e83ec06d19f4b017eb2c2b09dccc`, tree `11b5deccfd3490c175f53ece20335ddb30854627`. A new isolated worktree was reconstructed from the previous complete #7410 snapshot plus the eight exact daemon/component files. Its full Git tree matched the target before the two edits. Local snapshot commit `37b6e7b553b35bd621442a03a1e3169704a4f7be` is source-only local history, not the upstream commit history.

The source change is two test files, +20/-1:

- `queue_start_while_active_returns_busy_and_preserves_the_queue` now waits for the persisted queue to become empty, refreshing after queue-change notifications under one unchanged 10-second `READ_TIMEOUT`. Its original final-empty assertion remains.
- `guardian_receives_exact_trigger_for_single_network_request` keeps its original equality assertion and prints the already captured `exec-network-single` output on failure. Missing captured output is displayed as `None`.

All seven original queue assertions, busy error, unchanged queued row, client IDs, matching completed turn, and final queue check are retained. The queue loop has no sleep or per-notification deadline reset. The Guardian test keeps its 1,000 ms yield, all three sequential mock responses, permissions, expected trigger, and existing timeouts. Test counts and gate configuration are unchanged.

## Original official evidence

GNU job `141415807803` contained failed attempts for both cases on the original #7423 source head `ed6f53512b8b6bb27c9b26723771c18f64c0bb28`; the original GNU job ultimately succeeded using its existing Bazel retry behavior. These observations are not candidate test results.

The complete original GNU log is already archived at [this fixed #7423 archive commit](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5af43fdcaeabf30328b4768cd5f617ec9c89db04/qualification/infer-issuer-fixture-20261129/native-linux-original-head/job-141415807803.log.gz). The archive commit stores evidence; it is not the source head qualified by that old log.

- Full raw log: 1,071,069 bytes; SHA-256 `675d36a8d410525e7781ba1f34af64d712df061c35b31c9ae3b14f787985c4c4`.
- Published gzip: 112,924 bytes; SHA-256 `ba9b59bf131002d123ad6d58c2ec383a861e329d2030bd37a35d4e463d2ce066`; Git blob `428b6ef1e4ac2cdd776aa4210ade007bbbe7d617`.
- This package retains the complete original failing test-output blocks for queue and Guardian, with their source-log provenance.

The queue block records an enqueue notification while the test awaits the busy error, the correct busy response and unchanged row, the expected queued client ID and completed turn, then a list that still contains that row. The final empty assertion fails immediately. No later settlement notification is observed in this block, so eventual settlement is not claimed from the log.

The Guardian block only shows an empty actual trigger list against the expected exact trigger. It does not establish whether a child was still running, a sequential mock response was consumed by another role, inactive-turn policy denied a request, or another path occurred. The added failure message collects evidence without choosing a cause.

## Why the queue wait observes the right boundary

Core persisted admission and queue completion run in separate monitored tasks. The queue completion transaction marks the exact binding persisted, removes the row, and commits before emitting queue-changed. External turn-completed waits for Core's normal-turn finish but not for that separate queue transaction. The protocol defines queue-changed as a hint to refresh the current queue pages.

`TestAppServer` preserves nonmatching messages in its pending queue. A single extra notification wait could consume the old enqueue notification. The new loop instead checks current persisted state; stale or duplicate notifications merely trigger another read. A notification arriving during the list request is buffered for the next wait. A missing notification or failed settlement does not create a false pass.

The full-object thread-ID check is local to an isolated fixture: fresh home directory and server connection, initialization only in the builder, one explicit thread start, and no resume/fork/agent-spawn request. No shared multi-thread helper is narrowed.

Source references from the verified original source:

- [Queue dispatch and settlement](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ed6f53512b8b6bb27c9b26723771c18f64c0bb28/codex-rs/ext/queue/src/service.rs#L817)
- [Atomic queue completion](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ed6f53512b8b6bb27c9b26723771c18f64c0bb28/codex-rs/state/src/runtime/queued_items.rs#L866)
- [Turn completion boundary](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ed6f53512b8b6bb27c9b26723771c18f64c0bb28/codex-rs/app-server/src/bespoke_event_handling.rs#L189)
- [Notification buffering](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ed6f53512b8b6bb27c9b26723771c18f64c0bb28/codex-rs/app-server/tests/common/test_app_server.rs#L1782)
- [Public queue refresh contract](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ed6f53512b8b6bb27c9b26723771c18f64c0bb28/codex-rs/app-server/README.md#L840)

## Validation and limits

- Original `just fmt` from the isolated worktree's `codex-rs` directory: exit 0, 2026-11-29 17:46:43 UTC. Tools: rustfmt 1.9.0-stable and just 1.51.0.
- `git diff --check`: exit 0.
- The formatted source bytes exactly match the approved +20/-1 proposal. The two target file baselines match exact #7410, and the seven cited queue source files match the original failing head.
- No native Rust compilation or tests were run for this candidate, as explicitly scoped while shared resource work was active. No synthetic tests or alternate gate execution are substituted. Exact candidate CI is still required.

`evidence.tar.gz` preserves the earlier unapplied review as historical material, the original failure excerpts, baseline reconstruction, approved and final patches, formatter output/result, source hashes, and preservation checks. Its historical review is intentionally unchanged and still labels its own earlier stage as unapplied; the implementation records describe the later applied and formatted candidate.

This change does not claim that the old GNU retry success qualifies this candidate or any later head. It also does not establish a production Guardian root cause.
