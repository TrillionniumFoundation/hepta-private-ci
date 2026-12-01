# Exec-server retention wait correction

## Status and scope

Prepared for a direct child of `c6b55e442035e86812713c8429950f3decd442f9` on PR #7780. Candidate tests have **not been executed**. The original required Windows shard 3 gate must validate the new commit; this change adds no workflow, retry job, skipped case, timeout increase, or test filter.

The production file `codex-rs/exec-server/src/local_process.rs` is unchanged at Git blob `927276f36e75669c7b44384075d8c0d1e98a634e`. Only the existing handler test's fixed sleep and the README's description of the same lifecycle are changed.

## Observed original failure

- Repository: https://github.com/TrillionniumFoundation/hepta-private-ci
- PR: https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7780
- Job: https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/46572534026/job/142387513885
- Job name: Bazel / Bazel test on windows-latest for x86_64-pc-windows-msvc shard 3/4.
- Actual checked-out PR merge: `15ece73a5dfcfbda410acd60bc2bd32d0b701451`.
- Test target: `//codex-rs/exec-server:exec-server-unit-tests`.
- Actual target result: **251 passed, 1 failed, 0 ignored, 0 measured, 0 filtered out**, completed in 13.80 s.
- Sole failing case: `server::handler::tests::output_and_exit_are_retained_after_notification_receiver_closes`.
- Failure at `exec-server/src/server/handler/tests.rs:329`: the real same-ID start returned code `-32600`, message `process proc-notification-fail already exists`.
- The complete decoded job log is preserved in `original-windows-shard3-job-142387513885.log`; SHA-256 `7f89024d8cbca5b4177455b3c246d9577ef6f27c325566ef1e54f9960c764cdb`, 434125 UTF-8 bytes, Git blob `cbe40dcef4d150e71309a9c37ab0d347b8a9296e`.
- The log displays the same failure and summary at 04:09:57 and 04:11:47. These are duplicate presentations of **one observed target execution**, not two independent failures.

GitHub API reads of main `a50fce5fce9a09bfc276b37dcb9f56bd179d8ab4`, PR head `c6b55e442035e86812713c8429950f3decd442f9`, and actual merge `15ece73a5dfcfbda410acd60bc2bd32d0b701451` returned identical relevant source blobs:

| File | Git blob in all three commits |
| --- | --- |
| `codex-rs/exec-server/src/local_process.rs` | `927276f36e75669c7b44384075d8c0d1e98a634e` |
| `codex-rs/exec-server/src/server/handler/tests.rs` | `1fb96850ed0f9954034de9e0cd0600664890ee8f` |

## Why the waiting condition changes

The original test already waits for `ReadResponse.closed`, checks the complete output and exit code, sleeps 100 ms, then starts a real process with the same ID. In `maybe_emit_closed`, the production implementation marks the process closed and publishes its Closed event before spawning a separate cleanup task. That task starts its retention sleep when polled, then obtains the process-map lock and removes the entry. Test builds retain for 25 ms; ordinary builds retain for 30 s.

Observing closed and sleeping does not establish that the cleanup task has completed. In a delayed runtime, the test and cleanup task may both become runnable before the cleanup task removes the entry. This is a source-supported explanation for the observed failure; the original log does not trace the precise task interleaving.

Notification delivery failure does not skip the cleanup task in this path: the cleanup task is spawned before the final closed notification is sent, and notification errors are ignored. This review does not establish a missing production cleanup path.

The corrected test waits within the **same 100 ms budget** for `process/read` to report exactly the unknown-process error: code `-32600` and message `unknown process id <id>`. While the retained entry exists, it must remain closed. Other errors fail the test. The loop yields between observations. The original real same-ID `exec` call remains after this observation and must succeed.

The original complete output assertion, exit-code assertion, notification-receiver closure, 5 s process-closure budget, and 100 ms eviction-wait budget remain. No process-start retries are added.

## Documentation correction

The README previously described `process/closed` as arriving after handle removal, while the implementation and existing retention tests keep a closed entry readable until later eviction. The amended paragraph states that closed means exit and output-stream closure, retained output and terminal state remain readable, and the ID remains reserved until eviction. This documents existing behavior; it does not change the protocol or production lifecycle.

## Checks actually performed

- Both parent source files were fetched at the pinned PR head; expected parent Git blobs were verified.
- The production and test blobs were compared across the three commits listed above.
- The candidate source diff contains one test-wait replacement and one README paragraph replacement.
- `git diff --check` on those exact parent/candidate files: exit 0, no output.
- Local Rust formatting and compilation were **not run**: this execution environment has no `rustfmt` executable. The patch was manually checked against the surrounding formatting; native repository format checks remain authoritative.
- No candidate test, native Windows execution, new GitHub Actions run, commit, branch update, or PR publication was performed by this preparation.

## Required validation

The root owner will append these changes to PR #7780 and use the unchanged required Windows shard 3 workflow to exercise the full original exec-server unit target, including all 252 cases. Retain the resulting complete log and exact candidate commit identity whether the gate passes or fails. The candidate must not be marked passing until that execution succeeds. Any repeated execution is separate evidence and must not erase an earlier failure.

The existing late-output retention and closed-process eviction tests remain in the target. No reduced target or synthetic process model substitutes for the required gate.

## Adjacent work reviewed

PR #7688 changes the detached-session integration fixture; #7691 changes forward/resume qualification; #7727 changes source-custody qualification. Their changed-file lists do not include this handler unit test or production retention implementation. Queries for the complete failing test name, notification receiver, and local_process retention did not identify a direct open owner.

## Source references

- https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a50fce5fce9a09bfc276b37dcb9f56bd179d8ab4/codex-rs/exec-server/src/local_process.rs
- https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a50fce5fce9a09bfc276b37dcb9f56bd179d8ab4/codex-rs/exec-server/src/server/handler/tests.rs
- https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c6b55e442035e86812713c8429950f3decd442f9/codex-rs/exec-server/README.md
