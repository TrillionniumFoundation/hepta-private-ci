# Independent algebra and source review

Review scope: root's frozen physical-gauge theorem/source, the pinned original
`joint_kernel.py`, and the independently recovered `joint_law.py`. This review
does not execute either original law or the primary audit. Numerical checks are
separately prospective under PLAN.md and are not preclaimed here.

The scale equivalence is valid in exact real arithmetic. With fixed normalized
grid and fixed dimensionless drive, simultaneous multiplication of boundary,
diffusion, drift bias/gain, reset means and reset width by c leaves both the
diffusion rate sigma^2/(2 dx^2) and drift rate mu/(2 dx) unchanged. Every reset
Gaussian standardized edge is unchanged. Recovery rate is held fixed. The
seven listed ratios/rate therefore suffice to reconstruct the ideal generator.
The raw lift correctly changes raw coordinates0..3 and leaves4..7 unchanged,
since the latter reset means and width already scale with boundary. The stated
strict interval is the intersection of sigmoid/tanh inverse domains. For finite
raw inputs it contains c=1 locally. This proves a nontrivial gauge direction and
rank at most seven, not complete identifiability of the seven invariants.

`joint_kernel.py` uses normalized node positions, normalized thresholds and
standardized free-Gaussian features, so these supplied features respect this
equivalence. Its `coordinates()` method returns physical positions and scales
with c. A downstream fixed absolute threshold, fixed physical start or separate
boundary feature would break the claimed observational invariance. The theorem
already excludes these cases. No claim is made about an arbitrary downstream
consumer of exported physical metadata.

The first-hit separation is correct for an active initial distribution. Before
the first boundary hit, the killed active block and active-to-boundary exit
vectors determine the complete first-hit law. Replacing both refractory rows
by zero gives its absorbing realization. Reset means/width and recovery rate
do not enter that block; they do enter subsequent returns, repeated crossing
counts and deadline endpoint signs. The event-count augmented block has the
correct row-vector orientation: its top-right integral is
integral exp(s G) K ds. An initial refractory state is outside the asserted
virgin first-hit comparison; the primary code correctly compares counts and
first-hit probabilities only on active rows.

The 2x2 block intervention is valid as an ideal generator experiment when each
component row is conservative. A necessary wording qualification concerns
literal stored F64 arrays: their exact dyadic row sums need not be zero even
when `np.sum` reports a tiny residual or zero. Thus the frozen theorem's phrase
that all four hybrids are legal generators in exact arithmetic must refer to
the ideal real parameter construction, not automatically to the archived F64
words. The primary result already reports numerical row-sum residuals and
normalizes transition rows for endpoint comparisons; those operations are
diagnostics, not a proof that raw literal exp(tG) is exactly stochastic. The
independent run will report exact dyadic row-sum residues explicitly rather than
silently changing a diagonal or normalizing a generator.

The source's reliability input enters drift as symbol*(2*reliability-1). The
audit's fixed drive is an effective dimensionless drive; scale invariance holds
for any such fixed drive. The reconstructed benchmark tables at drives-1/0/1
are not evidence for every arbitrary inference API argument without that mapping.

Finally, large invariant reset discrepancies and a smaller hybrid table error
do not prove a policy repair or causal end-to-end return improvement. The
original learned stored T/C pathway, independent reference environment,
posterior/decoder model, action head and utility contract remain distinct.
The fixed candidate pool is not changed or selected by this review.
