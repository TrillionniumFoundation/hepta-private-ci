# An exact normalized positive sampling distribution on the Q40 grid

The [pointwise integer program](CONTINUATION.md) can round a positive
probability to zero or fail to normalize. Keep the same count bounds,
symbol ordering 0 through 256, D=3/4, order, panels, epochs and pinned
native toolchain. Define B(r) as the rounded cumulative mass for
symbols with index strictly less than r. Use cumulative numerator counts
and cumulative positive support counts in the same recurrence with
nearest ties up at scale S=2^40. Endpoints 0 and S must be exact.
Enforce the positive distribution with one unit per symbol and
nearest rounding of the remaining S−257 units. Compute the scaled
integer product without a 128-bit primitive. Prove monotonicity, strict
positivity, exact sum and an absolute probability bound. Provide
a rare-symbol counterexample against using a uniform relative bound
from the absolute estimate alone.

Evaluate every unique true query from all eight previous panels from
two adjacent boundaries per query. Compare HIA output bytewise to
an independent unbounded-integer implementation. Report true-target
minimum, log-loss distortion, largest pointwise difference, wire and
time including host preparation. Use the same 64 entire contexts per
panel. Verify CDF inversion by testing the first and last tickets in
every valid symbol interval there. Require zero missed tickets, a sum
of S for every checked context, all output words positive and an
absolute difference at most 263/S plus float64 tolerance. Include
malformed local summaries and machine-width boundaries. A submitted
wire is a sparse extract from the caller's private model. Cross-row
support and authorization are still caller obligations. Do not export
sampled text or model state. No claim about service quality.
