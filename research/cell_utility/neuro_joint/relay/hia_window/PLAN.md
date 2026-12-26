# HIA batch projection from raw binary64 bits and two-label cost bounds

Keep all [four-slot gate](../window_gate/PLAN.md) inputs, budgets and
schedules fixed. Use the original frozen experts and six prior public
teacher panels. Bind programs, native artifacts and input digests before
testing replay. No new teacher actions or external service calls.

## Kernel

Move bracket generation, nearest-even rounding and both label charges
into HIA. Accept a little-endian input of consecutive (proposal,
reference) binary64 pairs and one scalar unsigned budget b. Require
1 through 256 rows, exact byte sizes and $0\le b\le 2^{48}$. Accept
both signs of zero, including reference negative zero. Reject negative
nonzero, nonfinite and above-one values. Prevalidate all inputs before
the first output store. For each pair emit the same clipped Q24 value
or fallback sentinel as the scalar gate, and the two upper charges
offset by $2^{48}$ as unsigned words. The caller must preserve the
reference bits on fallback.

Compile twice with the prior pinned HIA backend and the borrowed-buffer
ABI. Verify image identity, endpoint bit patterns, subnormal and halfway
rounding, malformed final row without earlier stores and all returned
charges against the scalar implementation and independent host integers.
Compare a subset in the Core interpreter. Use the emitted charge values
for actual bounded-window task debit, settlement and expiry. Keep the
caller responsible for expert probabilities, trusted labels and the
four-slot state machine.

## Replays and costs

Verify bitwise equality to the prior host-plus-scalar projection for
every decision, both charges and fallback. Require exact aggregate
identity to the four-slot study for all methods, including missing
feedback and full prefix excess checks. Use the same task records to
measure separately the previous scalar path, host integer path and
new HIA batch path including marshaling and output conversion.
Warm once and use five passes rotating path order within each task.
Time the uninstrumented kernels separately from verification. Include
bytes per input and output, per-task latency quantiles, totals and
compile costs. Report whether batch wins on median task latency and
total time against both alternatives. State the remaining Python
responsibilities and all failures. No claim of distributed speedup.
