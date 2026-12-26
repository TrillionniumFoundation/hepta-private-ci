# Direct incremental and retractable continuation estimates

Implement a local in-memory model for the same approved answer projection
as [the private observer](../../host/replies/README.md). Keep it a research
backend using public simulations, entirely separate from durable structural
state. Use a per-owner sparse order-five table and one shared six-level
index with exact signed integer edits. No cross-user release. Track count,
context mass and unique-target mass at each level. Only propagate
a lower-order unit if a distinct predecessor appears or disappears.

Prove order-independence, prove the affected suffix chain length and
expected hash-operation bound. Prove which source statistics suffice
to remove an entire owner and give a counterexample to removing a
source from only a sum of locally smoothed probabilities. An opaque
event can add at most once and must survive source withdrawal as a
marker only. Check invalid amounts, cancellation, stale version,
foreign owner, marker collision and double withdrawal before mutation.
Constrain frame vocabulary and byte strings. Thread synchronization,
power failure and adoption are separate concerns.

Replay 4,176 approved public [teacher answers](../teachers/README.md)
sequentially by source and in round-robin order. Measure exact
probability of the current response on pre-update history under
both G and KN. Use matched units and report prequential log losses.
Evaluate cold starts and post-withdrawal counterfactuals. Check exact
maps and scoring against independent full rebuilds after each source
boundary, after both withdrawal orders and at powers of two. Include
a per-answer excerpt of at most the first 128 updates per domain
benchmarking full rebuilding without new raw parsing, and report
tail latencies in the real update stream. Retain only aggregates.
No claim of novel smoothing or O(1) source deletion.
