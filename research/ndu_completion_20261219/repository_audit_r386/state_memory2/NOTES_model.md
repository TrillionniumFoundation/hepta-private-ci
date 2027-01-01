# model/memories.rs — complete semantic read

Fixed baseline: 85f378d4738b655294ff3b31647a2817ba87232c.
Path: codex-rs/state/src/model/memories.rs.
Blob: 7b1ab48b1d49b16e20df7ea77294378ba2f17b5d; 2745 bytes; SHA256 f411426b806e4bd7a6362e198b27d1824a5fecd6381459cd91a9f6cbbd4ee527.
Read scope: lines 1–80, continuous through EOF. No execution.

Stage1Output is the full memory material plus source/update identity and current thread metadata. Stage1RecallCandidate is deliberately narrower: summary, thread, source/generated times only; it omits raw memory, path, slug and branch and does not derive Debug. These are data contracts, not authorization or size checks by themselves; runtime SQL and provider-side admission must enforce those conditions.

Stage1JobClaimOutcome separates up-to-date, live owner, backoff and exhausted retry outcomes. Phase2JobClaimOutcome has global ownership/watermark, backoff, cooldown and already-running outcomes. No new variant or cap is proposed. Stage1StartupClaimParams exposes caller-provided limits; the concrete startup caller uses existing configured limits and scan limit 5000.

No standalone P0/P1 was established in this 80-line type module. Complete equality/Clone behavior supports exact output assertions in the proposed selection regression; it is not evidence that such a regression has run.
