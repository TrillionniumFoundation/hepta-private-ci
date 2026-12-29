# Collection amendment V2

This amendment corrects two collection defects found by the independent root review before any build, test or numerical invocation. The complete V1 source freeze, its commands and the original prospective protocol remain retained. No Rust algorithm, fixture byte, threshold, repetition count, stopping budget, native model call or 96-entry order changes.

## Separate the nextest store from the compiler target

CARGO_TARGET_DIR remains the separately owned evidence-root/target-v1, used to identify the release test executable. The explicit junit_store is now evidence-root/leaf-v1/codex-rs/target. The original nextest default store belongs to the leaf workspace; it does not follow CARGO_TARGET_DIR.

Before the first conformance command, the collector verifies that junit_store/nextest/local/junit.xml does not already exist. An unexpected old file is retained with its actual bytes and binding, then the gate refuses before a child starts. It is never removed to obtain a fresh-looking result.

Before every comparison invocation, the preceding actual JUnit is copied into that trial's PREVIOUS_JUNIT.xml and its path, byte length, SHA-256, device/inode and modification/change times are retained in PREVIOUS_JUNIT_BINDING.json. A missing predecessor stops before the next trial.

After a child returns, a single actual byte read supplies both the retained junit.xml and the parsed testcases. Its file metadata must stay unchanged across the read. JUNIT_BINDING.json retains both current and previous bindings and the actual command-start time. An old modification time or an exactly unchanged prior binding refuses. Even refused current bytes remain preserved; no old report is presented as a fresh one.

## Preserve child identity and observed exceptions

run_owned now covers Popen, PID-receipt publication, wait4, timeout signals and output handling with exception collection and a finally cleanup path. Every observed exception retains its phase, original type/message and traceback. Once Popen returns a handle, its actual PID remains available in the terminal result and in the outer runtime's emergency stderr record if local publication fails.

Only a successful wait4 of that exact owned PID establishes terminal_confirmed. Once reaped, the PID is never signalled again, including when a later conversion or log write fails. Signals are restricted to the process group created by start_new_session and are preceded by a successful own-child waitability check. A wait error that prevents confirming ownership does not authorize signalling an arbitrary or potentially reused PID.

The ordinary timeout retains the configured watchdog, a bounded TERM/KILL sequence and an explicit unresolved outcome if the child cannot be reaped. Exception cleanup is also bounded. PID-publication or wait failures therefore do not bypass cleanup. Every actual signal attempt and whether it was sent are retained.

If Popen raises without returning a handle, launch is explicitly unresolved; no child identity is invented and no arbitrary process is signalled. If no launch was attempted, the record says not_started. If the returned child cannot be reaped, the record says owned_child_unresolved and carries no invented exit code or CPU usage.

The original child stdout/stderr are flushed, synced and closed in finally where possible. Failures in those operations or later byte binding are retained as infrastructure errors. A command.finish.json acknowledgement is returned only after its actual create/write/sync succeeds. A partial or unsynced finish file is not treated as a successful terminal receipt.

The driver rejects an infrastructure error, missing terminal confirmation or failed terminal publication even when an observed child exit happens to be zero. It does not accept an experimental observation solely because a result file was created.

## Campaign completion and actual limits

The campaign's observed-exception boundary now includes initial order/start publication and the per-trial collection loop. It retains the failure and traceback, rechecks source/leaf/executable bindings, and attempts CAMPAIGN_FINISH.json with the exact completed observations and remaining order. No retry, resume into an empty result directory, or replacement of a failed invocation is added.

If CAMPAIGN_FINISH publication itself fails, the outer durable runtime receives the complete unpublished finish record and the original publication exception on stderr, and the command fails. Unwritable storage cannot honestly be described as a successful durable receipt. Abrupt external controller death or machine loss also remains distinguishable from an observed/reaped terminal; retained start/PID records support later inspection but do not fabricate an exit acknowledgement.

All comparison, conformance and analysis arguments remain the already registered ones, with the new source-freeze identity. The revision only changes collection, ownership cleanup and their evidence. No known collection failure was deliberately triggered by executing V1. Actual model and gradient evidence is still pending the independently reviewed corrected collection path.
