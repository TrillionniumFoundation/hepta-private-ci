# Q24 population state: what the source does and does not prove

This is a source-level mathematical derivation, not a Rust execution result or
a proposal to remove intentional memory. The exact source is
[population_v2.rs at published 64b790b](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/64b790b87e799adfa184652a9a32020ff10b4a1d/codex-rs/hepta-neuron/src/population_v2.rs),
whose Git blob and SHA256 are recorded in [SOURCE_MAP.json](SOURCE_MAP.json).

## An accepted family with persistent state

Let `Q = 2^24`. Choose temporal width 1, activation width 5, global top-k 1,
one population covering all five activation coordinates with local top-k 1,
and five distinct projection edges from temporal coordinate 0. The edge to
activation 0 has weight Q; the other four have weight 0. There is no inhibition.
Set `activity_decay_q24`, `eligibility_decay_q24`, `target_activity_q24` and
`threshold_rate_q24` to zero, and both threshold bounds to zero. Use nonzero required binding digests and a valid
generation. These choices satisfy the numerical configuration bounds: every
activation target has a projection, including the four zero-weight edges.

The temporal scalar update is exactly

\[
x_{t+1}=\operatorname{clip}_{[-8Q,8Q]}
\left(\operatorname{trunc}_{0}(d x_t/Q)+u_{t+1}\right),
\]

in raw integer Q24 units. The source accepts every integer decay `0 <= d <= Q`.
For the nonnegative examples below, activation 0 equals this temporal scalar;
the other activations and all thresholds are zero. The activity/eligibility
fields do not feed back into it under this configuration.

For `d = Q`, first-step drives 0 and Q create two valid histories with states
0 and Q. Give both histories a common suffix of zero drives. The next states
are again 0 and Q. Induction proves the same separation after every allowed
continuation length. There is no decreasing influence of that initial impulse
in this numerical recurrence. The runtime sequence and clock are bounded u64
values; this argument does not claim an infinite executable trace.

## A strict real-valued decay is insufficient for exact forgetting

Set `d = Q/2`. First-step drives 1 and 2 create raw states 1 and 2. Thereafter
give both histories the same raw drive 1. The exact updates are

\[
\operatorname{trunc}_{0}(1/2)+1=1,\qquad
\operatorname{trunc}_{0}(2/2)+1=2.
\]

Both states are fixed points under the same future input. Their persistent
separation is one Q24 unit, not a large empirical model error. The continuous
affine map with slope 1/2 is a strict contraction, but this implementation
also quantizes at each step. Changing the validation to `d < Q` alone would
not establish exact echo-state uniqueness for the integer recurrence.

A useful weaker bound is available for the temporal substate. In real units,
each multiplication has truncation error smaller than `1/Q`, and clipping
does not expand distance. With `rho = d/Q < 1` and the same future drives,

\[
|x_t-y_t|\leq \rho^t |x_0-y_0|
+\frac{2}{Q}\frac{1-\rho^t}{1-\rho}.
\]

This conservative bound includes a quantization floor. It is **only** a
bound for the temporal recurrence. It does not prove contraction of the
whole state, whose inhibition, thresholds and hard top-k require their own
joint conditions.

## Hard top-k needs a margin condition

Consider candidate scores `(Q+1, Q, 0, 0, 0)` and
`(Q, Q+1, 0, 0, 0)`, with one population and top-k 1. Their input infinity-norm
distance is 1, but the selected activation vectors have infinity-norm
distance Q+1. Both winners are strictly positive and below the 8Q clip.
This is a large finite amplification at an ordering boundary, not a claim
of topological discontinuity on a finite grid. The deterministic tie break
does not eliminate it because these two inputs are not ties.

An ordering margin larger than twice a known score perturbation bound can
protect the winning set in that local region. Such a margin must be checked
for the actual population and global competition, and does not by itself
bound the other recurrent states or a downstream action decision.

## Consequence for the training proposal

The source can intentionally represent persistent state. This does not make
the mechanism incorrect or rule out useful readout learning. It means that
reservoir universality and fading-memory theorems cannot simply be attached
to every accepted configuration. A chosen training profile needs explicit
state/reset rules, a tolerance-aware stability claim, and observed margins
where routing or competition depends on state. Fixed-feature ridge proofs
remain conditional on those features; they do not certify their semantics,
their history dependence, or foundation-model universality.
