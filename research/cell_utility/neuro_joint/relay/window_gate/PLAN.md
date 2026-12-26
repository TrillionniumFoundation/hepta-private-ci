# Bounded delay slots and a native HIA projection on a Q24 grid

Follow up [delayed feedback](../delayed_mix/PLAN.md). Reuse its frozen
expert matrices, six public panels, three seeds, two orders and four
fixed receipt schedules, without new labels. Prior results are public
within the repository. Compile and test the HIA arithmetic on synthetic
inputs. Bind code, HIA source, native artifact, fitted state identifiers
and input programs before scoring the replay.

## Decision unit and integer accounting

Let $Q=2^{24}$ and $M=Q^2$. For binary64 reference $q$ store
$l=\lfloor Qq\rfloor,\ h=\lceil Qq\rceil$. Round the proposal to its
nearest even grid point. Fit the output s to the largest feasible
integer interval satisfying

$$
s^2-l^2\le b,\qquad (Q-s)^2-(Q-h)^2\le b,\qquad 0\le s\le Q.
$$

If $b=0$ or the interval is empty, return the original binary64 q
using a fallback flag and book zero excess. Inputs with invalid
ranges or bracket width are errors. Compare a scalar HIA implementation
with an independent integer-square-root expression. Compile twice
with the existing pinned Hepta backend. Verify boundary, malformed
and random vectors, then check every real decision. Keep integer
bounds and the host-provided bracket distinct. The host remains
responsible for obtaining the bracket, choosing the proposal, issuing
messages and applying feedback.

Start at $\lfloor M/50\rfloor$ units and reserve half available balance,
rounded down. Use the larger of the two displayed differences per
event before receiving the label. On receipt use just the observed
label's expression. Round task means upward in both cases, including
negative means. Reference fallback has zero debit in both cases.
Saturate reusable balance at M by forfeiting the excess. Prove that
prefix bounds survive rounding, saturation, expiry and missing labels.
Check actual binary64 loss differences retrospectively with exact
rational arithmetic. Test zero allowance, outward brackets at endpoints
and subnormals, integer limits and receipt rejection.

## Retention and empirical comparison

Use four task slots. At issue index i expire any unconfirmed task
i-4 before reuse. Process receipts due at i only after issuing task i.
Thus a three-step delay is accepted and a four-step delay is stale.
Permanently charge an expired task its booked upper bound. At the end
drain scheduled feedback, then retire all outstanding reservations.
No duplicate, stale or malformed receipt may change the balance,
slot occupancy or expert weights. Limit task size to 256 decisions,
fail closed on overflow and reject reused or out-of-sequence indices.
All accepted feedback updates the unguarded proposal weights exactly
as in the prior replay. Use a fixed-size array and disclose its bytes,
including expert forecasts held for delayed updates. Separate actual
allocated arrays from Python overhead and from offline audit storage.

Give exact excess checks relative to binary64 q, maximum prefix,
Brier, hits, reference fallback, timing, clipping and receipt counts
for each schedule and direction. Compare with the previous arbitrary-
precision replay at equal label budget, recording drift in losses,
latency and memory limits. Include HIA build cost, interpreter or
independent scalar checks and timing of native calls. Test improvement
over q in every panel and every order. Report failures. No inference
about external receipt authenticity, network latency or deployment.
