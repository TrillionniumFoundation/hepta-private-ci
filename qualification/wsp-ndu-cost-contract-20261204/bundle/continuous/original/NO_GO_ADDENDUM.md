# Post-outcome closed-form explanation of the continuous-cost counterexamples

This corollary was derived after the retained all-real-initial-cost diagnostic.
It simplifies a class of counterexamples; it is not a new held-out test and
does not change the older finite-Q32 context result.

At state s suppose the baseline immediately chooses CALL or PUT, with success
probability p_win bounded below by p_min>0. Suppose the candidate first chooses
a continuation whose every supported first edge costs at least f_min>0.
All later fees are nonnegative; the largest terminal reward is one.
For any C in (max(0,2-f_min),2), every candidate outcome has cost exceeding two,
so the candidate utility is exactly -1. The baseline utility is

    -1 + p_win*(2-C) > -1.

For the current fee domain 0<f_min<=1, choose the exact rational cost
C=2-f_min/2. The candidate-minus-baseline difference is at most

    -p_min*f_min/2 < 0.

This contradiction is independent of later continuation quality, future
probabilities, weights and search effort. The policy is held fixed as the extra
initial-cost argument changes. A policy allowed to choose a different first
action at this larger cost is outside this no-go statement.

The proof does not cover baseline STOP, a supported zero-fee first edge,
refunded costs, extra positive path rewards or discounting. If the true success
probability is positive but its verified lower bound is zero, the pointwise
theorem still holds but this interval certificate is unresolved.

This explains why a zero-cost-root improvement can fail the stronger uniform
cost criterion: additional information may be useful before losses saturate,
yet paying its fee after most of the cost allowance is spent destroys the
remaining upside. It supports representing the intended cumulative-cost
variable explicitly when that variable is part of the decision contract.
It does not prove that existing native paid-charge inputs are insufficient
for every narrower contract or that the original 5,219-context gate failed.
