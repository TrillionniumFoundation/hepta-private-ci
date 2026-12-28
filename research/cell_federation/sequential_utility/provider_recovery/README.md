# Original provider result recovery

This opt-in Rust ingress binds the actual ProductEvaluationRunner's consumed final-holdout plan to one retained original provider response. The complete contract is CONTRACT_V2.md; CONTROLS_V2.json registers sixteen finite synthetic controls. These files do not claim execution or success.

The fresh path uses the existing budgeted authoritative consume, syncs a new claim before calling the provider, and retains every representable original input before semantic evaluation. The historical path calls no provider method and performs no new consume. Missing originals, including an empty replacement file, remain pending.

FinalHoldoutCurrentStoreV1 explicitly requires authoritative linearizable reads. Both fresh and recovered paths perform their last current-fence read after the actual shared comparison and receipt construction. That read is a currentness linearization point, not perpetual permission. The original budget/CAS rejection, source grants and qualification/publication owners remain unchanged.

The separate append-only file holds one header, one claim and one complete response, with a 32 MiB body plus at most 4 KiB framing and joint count limits. Write/sync uncertainty poisons the handle. Cold recovery validates exact existing bytes and successfully syncs that same original file. There is no tail repair, refund, replacement observation or exactly-once external-effect claim.

Original input and consumed-record identities are retained under the declared local owner/storage assumptions. Equality of a recomputed temporal statistic also requires the same actual comparator implementation, configuration and numerical semantics. Declared host profile digests do not attest installed code; cross-version statistical identity remains a separate gate.

## Reproduction boundary

prepare_leaf.py reads the exact base Git dependency closure and isolated overlay without compiling. It declares a Cargo leaf and source mapping, preserves actual inherited dependencies/lints/profiles, and removes only nextest overrides naming absent packages. The full scoped selected-crate gate is not a full-workspace gate.

run_validation.py executes one reviewed frozen stage: the complete selected-crate test gate, scoped just fix, or just fmt. Automatic retries are disabled. Each stage retains its actual command, stdout, stderr, source hashes, exit and whole-command process usage. The original tested_source_commit stays null for an uncommitted overlay; later commits are not backfilled. Tests do not automatically run again after fix or formatting.

The sixteen controls use actual Unix files/processes plus a synchronized functional CAS model for takeover. One ignored test function is an explicitly invoked subprocess entry point and is not a passed control. Raw provider data are synthetic. R06 distinguishes real process-exit/lost-ack recovery from an injected sync-return error after actual complete writes; the latter is not a physical filesystem failure.

measure_owned_child.py records wait4 CPU and wall for actual child commands. R15 runs raw original-read and same-original comparison separately, including their actual startup, load, decode and comparison. Collector overhead is excluded and labeled. The two invocations are not subtracted or divided into independent units. These are not full native inference/training cost measurements.

All readbacks remain DENY_ALL. Ordinary provider installation, caller migration, current source-use/retention authorization, real prospective independent outcomes, global source deduplication, Python/native risk handoff, final publication recovery and cross-host consensus remain outside this local persistence guarantee.

## Pre-execution review amendments

The source-review V3 execution keeps the same sixteen registered control identities. Its JUnit readback names the actual leaf workspace output, refuses a pre-existing receipt, and retains and parses one original byte buffer. The isolated leaf's scoped `just fix` includes `--allow-no-vcs`; clippy still runs.

The Unix fixture owns a fresh process group for each collector and its Rust helper. An `OwnedChild` guard requests whole-group termination on a timeout or an earlier assertion/barrier failure and retains signal/reap errors. Before a collector receipt has been checked, the parent does not reap that group leader, preserving its PID ownership while cleanup is requested. Raw stdout/stderr files exist before the child starts and survive an unwinding test.

The collector performs actual `wait4`, records its raw exit status and measured CPU, and publishes a 108-byte `HPWAIT01` handoff frame binding its PID/group, the actual Rust child PID/group, exit status, wall/CPU fields, completion and SHA-256 of the exact original JSON receipt. The parent validates those fields and the original receipt bytes before sending a private stdin ACK and reaping the collector. This is a test-only observation format, not a production result or source-provenance credential. No additional Rust dependency is introduced; the existing `Digest32::of_bytes` implements the same ordinary file digest.

An absent, malformed or incomplete handoff never proves helper termination. Cleanup records distinguish an attempted group signal and leader status from a verified Rust `wait4` receipt; missing CPU remains unavailable. The registered helper contains no process-spawning provider. Collector digesting, receipt/handoff work and parent verification are outside the separately recorded Rust-child CPU scopes. No new forced outer-timeout experiment or additional control identity is added, and none of these harness revisions grants statistical, release or reward authority.
