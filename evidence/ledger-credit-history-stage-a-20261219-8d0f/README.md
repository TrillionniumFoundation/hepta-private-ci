# Stage A: retained Outcome/Credit history through the native owner queue

This change makes the existing historical Outcome/Credit read reachable through the daemon's bounded, process-local typed owner queue. It preserves the original request and evidence checks and returns historical facts with `DENY_ALL` authority.

The source baseline is [51658ea5294b4ba235e2f68d135df125dd1245a2](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/51658ea5294b4ba235e2f68d135df125dd1245a2). The six Rust files in [SOURCE_MANIFEST.json](SOURCE_MANIFEST.json) are byte-for-byte the versions exercised by the captured native library suite. The complete tested source tree, before publication documentation, is `dade7dd58412293da9a829baad9ad380400185f7` with 12,602 source records.

## Behavior

`SharedTerminalRuntimeRequestV1::HistoricalOutcomeCredit` carries the original Decision predecessor, Decision, signed Decision evidence, and complete Outcome/Credit closure. Candidate and allocation counts are checked before admission to the existing 64-slot queue. The owner takes its existing writer lock, checks current admission and cancellation, and calls `read_outcome_credit_history_v1`. This historical read does not append a new ledger event.

The reply and recovery enums retain the historical receipt if the response receiver disappears. These are process-local messages. This stage does not implement a durable AuthBus request codec, a normal external RPC producer, or crash-safe storage of the complete caller request. The history result does not authorize a new append, ACK, payment, or FinalUse effect.

## Actual validation

The original command was:

```text
just test -p codex-hepta-agentd --lib --locked
```

The captured library run reports **270 passed, 0 skipped**, with all three new cases passing and no explicit retry elements in the current JUnit report. The JUnit UUID was matched to this invocation; a previous report was not reused. [NATIVE_VALIDATION.json](NATIVE_VALIDATION.json) records the exact result identities and time boundaries.

The three cases exercise:

- A real cold reopen after the original signed evidence expires; the historical read still returns the same retained facts while a new append using expired evidence is rejected. A lost response does not mutate the ledger bytes.
- Decision-only and Outcome-only states, the identity of the requested credit batch, conflicting original inputs, candidate/allocation limits, readiness and a closed queue.
- A real committed-but-unacknowledged credit followed by cold recovery after a read-only witness failure. This third case is Unix-gated; the captured run is a Linux run.

The suite command took 741.679636572 seconds including its build and test work. Nextest reported 152.001 seconds for the suite itself. The whole supervisor readback was 751.086221548 seconds. These are different, nested boundaries and are not throughput measurements. The existing target cache was explicitly reused; this is not a cold build benchmark.

Before the native suite, the repository's original `just fmt` and scoped `just fix -p codex-hepta-agentd --lib --locked` both exited successfully. The final suite ran only after the actual resulting source bytes were frozen and reviewed. Cargo dependencies, the lockfile, test profile, assertions, and limits were not relaxed.

## Failure and revision history

The first original Stage A library run had 267 passing cases and three new fixture failures. Those records remain retained. The fixture was corrected to use actual Fleet registration and the normal lifecycle, spawn-generation, admission and owner teardown sequence. The original three test bodies and production behavior were not weakened to obtain a pass.

An unexecuted fixture revision imported a macro that was not a direct dependency of this crate. That revision was withdrawn before execution; the dependency files were not changed. The later formatting/lint event completed both native commands but its controller correctly stopped when Clippy removed a redundant `.clone()` at the variable's last use in the fixture. That STOP remains a failure record. The final 19,515-byte fixture is the explicitly reviewed, subsequently tested version.

An earlier scoped Clippy pass also changed two equivalent `PoisonError::into_inner` closures in `compaction_checkpoint_host.rs` to method references. This mechanical sixth source is included explicitly. An unexecuted native-controller revision pointed at the wrong target-cache path; it was retained and replaced by an explicitly reviewed revision before this final suite.

The production queue changes are small; the larger new sibling files contain the lifecycle fixtures and three behavioral tests needed to preserve these boundaries. They form one reviewed, coherent validation stage. No unrelated code was reformatted for publication.

## Evidence and limits

[ORIGINAL_RECORD_IDENTITIES.json](ORIGINAL_RECORD_IDENTITIES.json) identifies the owner-retained complete native archive and the independent readback receipt. The archive contains 86 original members, including 85 manifest payloads, all 46 command streams, the complete source rosters, current JUnit, six actual Rust files and original controllers. It contains private host and orchestration records and is **not included in this public subset**. This directory is transparent code plus evidence identities and summaries; it is not a claim that the full original execution environment is publicly reproduced.

All production, ordinary-consumer, durable-AuthBus, automatic-ACK, new-credit/payment, and FinalUse qualifications remain false. A successful owner-local history route is one implementation step. Durable request retention and ordinary product callers remain separate work.
