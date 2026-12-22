# EXEC-ID-RESERVATION-01: release-free rejection before process launch

## Decision and observed scope

The production handler has a definite reservation leak on a synchronous command-resolution error. This is a source-level finding, with a minimal production postimage and an extension of an existing real Rust unit test. Neither Rust compilation nor native execution of this proposal has occurred. No ref has been modified.

Observed fixed sources and the complete immutable main snapshot agree. The four main bodies were fetched at commit 8b7e735bfd83099a13fcdab8d4073e512aaf141f. Their exact identities are recorded in 3643966c690c7ff066d71e292e1b5ef299edcddd. This is an observation at that commit, not a lease on a later main.

## Actual cause

In codex-rs/core/src/tools/handlers/unified_exec/exec_command.rs (2ef9c0f6baae48748cb2cb22e93202952759fbce), ExecCommandHandler::handle_call obtains an i32 from manager.allocate_process_id().await immediately before get_command(...).map_err(FunctionCallError::RespondToModel)?.

The real get_command in parent unified_exec.rs (f6a5bfa5423af952bca4b1f8788fd25760882ad7) returns Err when login:true is disallowed by the selected environment. It also rejects an explicitly selected shell in local zsh-fork mode. These errors return from handle_call before any process is opened and before any release_process_id call.

The actual manager (59bd75e4ab181aa9fe5a5c2fecb492f65b6f8146) inserts each allocated ID into reserved_process_ids. The returned i32 has no reservation guard. ProcessStore::remove, defined in the previously fully reviewed mod.rs (3762b7f437b275bf558c5bcc47b994d928fd6b0f), removes this set entry, but the rejected-resolution path never calls it. The later permission rejection, patch handling and manager open failure paths do contain explicit releases.

The process-count pruning and live-process listing iterate actual process entries; a reservation with no process entry is not reclaimed by those operations. terminate_all_processes clears all reservations. Consequently this finding concerns retained state within a manager/session, not persistence after all cleanup.

In ordinary random-ID mode, the source samples the finite range 1000..100000. Orphan reservations reduce this range; full occupation would prevent the allocator loop from finding a new ID. No exhaustion experiment, actual incident, 99,000-call test, or performance estimate is claimed.

## Minimal change

The production after image is 1a8a5f6bceca26c3dc9b9e1bbb6657773e91c7a7, 18,907 bytes. Move the sole allocation statement after successful get_command and its error propagation, immediately before extracting resolved_command.command. No other production byte changes.

This preserves the existing command-resolution error text and precedence. A rejected resolution no longer reserves any ID. Successful resolution still reserves exactly one ID before the existing authorization/process logic. No sandbox, permission, shell-selection, process limit or error-classification rule changes.

Other async cancellation windows after allocation are outside this repair. The proposal does not establish a general cancellation-safe reservation lifetime or prove all process resources are reclaimed.

## Real test extension

The existing codex-core unit method exec_command_rejects_login_when_selected_environment_disallows_it already constructs the real session/turn fixture, disables login in the selected environment, invokes the actual ExecCommandHandler and asserts the exact refusal.

Only that method is extended. The test retains an Arc to the session, obtains and releases one ID from its real manager before invocation, then obtains and releases another after the exact refusal. It asserts that they are equal with the message:

rejected shell resolution must not reserve a process id

The actual manager uses deterministic IDs under cfg!(test). With the original handler, the rejected invocation leaves the first ID reserved and the next allocation advances. With the candidate, the same free ID is available. No allocator mock, alternate handler, direct substitute resolver or spawned shell is used. The original cmd payload is retained, but the real login gate rejects before process launch. The complete test file still contains 15 test methods; this proposal adds assertions to one existing method.

Original test source: 775d78cc1f77093f27a67b683db63f5a9833c452, 17,899 bytes.
Candidate test source: 6c46421c254cf68585b0f98902dd8133296551b0, 18,420 bytes.
Full production/test inverse-reconstructible source delta: 302dbbbf7a992ae8f1490ba7f6f60a39fcacdab4.

## Necessary actual qualification, pending ROOT

Use the actual codex-core library unit-test closure so cfg!(test) is true in the manager. Preserve real dependencies, session fixture and handler. Offline dependency availability has not been observed for this closure. A compile or dependency error is a blocker, never the intended negative.

Minimal semantic phases:
1. Original production plus original existing method: one positive.
2. Original production plus the extended method: one Rust test failure with the specified reservation assertion, after the unchanged exact login-refusal assertion.
3. Candidate production plus the extended method: one positive, zero skips.

The expected qualified module name is tools::handlers::unified_exec::tests::exec_command_rejects_login_when_selected_environment_disallows_it. Confirm it with the real test binary's complete list before using an exact filter; no result is inferred from a zero-test run. Preserve full stdout/stderr, actual exit status, exact tested source and resource boundaries. Run the repository-required codex-rs/just fmt after the tests and retain all whole postimages/diffs. Do not silently call formatted bytes tested or run undisclosed post-format tests.

No H request, resource expansion, dependency installation, private-file upload or native command is part of this source package.
