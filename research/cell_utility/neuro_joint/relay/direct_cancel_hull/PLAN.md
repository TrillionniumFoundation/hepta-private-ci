# Is there additional guaranteed value in whole-graph reasoning?

Take the fixed forecast commitments and the disjoint greedy correction
in direct_cancel_cohere. Analyze all three panels separately. Keep
all key overlaps, including those inside a receiver. Hold the priors
and lists fixed and permit every joint hidden assignment consistent
with equality on shared keys. Do not assume status access, membership
in a training set or hidden global restrictions at prediction time.
The guarantee covers the sum of Brier losses over the whole batch.
This is a continuation on a repeatedly scored public simulator.
It does not inspect new labels or claim a new blind test.

Construct a joint distribution over assignments whose marginals
match the corrected forecasts. If successful, its expected payoff
upper-bounds any deterministic or randomized no-feedback correction
on that panel under the same adversary. Compare this upper to the
already verified disjoint-pair lower. Preserve gaps and distinguish
unconditional whole-batch observations from real-time causality.
Use shared-key atoms, eliminating private keys via a transportation
condition. Try first with all shared keys not required by constrained
tasks set to the normal state, then with every shared atom if small.
Bound enumeration at eight distinct shared atom types per component
after reduction. Accept only exact rationally checked marginals.
If this fails, use a common dense-law upper per component, keep
the disjoint lower and identify unresolved components. Test small
cases against enumeration, including a graph where pair projections
cannot capture all constraints and a graph with no shared-only
tasks. Charge the prior directory in full when discussing scope.
