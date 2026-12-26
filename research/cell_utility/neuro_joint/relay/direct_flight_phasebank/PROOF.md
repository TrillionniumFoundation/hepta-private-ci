# One public phase and two orderings of events

Write u_i and v_i for the conditional expected gains of the first
and second fixed causal route on deployment i under a specified
loss law. The routing policy never receives u, v or i's unknown
observations. Its inputs are the existing common prefix, reset
counter and the prior arrangement. The probabilities of the two
routes are a/b and 1−a/b. An independent common phase h is uniform
on the b residues. For every fixed public position j the number
of h making (j+h) modulo b less than a is exactly a. Therefore
for every order fixed independently of h, the mean sum equals

    sum_i [(a/b) u_i + (1−a/b) v_i].

The same equality holds for independent draws per reset or a
single constant choice across the batch. It requires exogenous
placements and a law fixed before the draw. It does not certify
pathwise equality. The phase variance and the variance of a common
choice follow from exact enumeration over the residues. For
independent draws, convolve conditional expected gains, weighting
the two alternatives by a and b−a. The total mass is b^n. These
are variances over the agreement randomness after averaging over
status, excluding all other sources. The switch expectation for
independent draws is 2(n−1)(a/b)(1−a/b).

## If the order can depend on h

Let k positions take the first route at a fixed h. The resulting
gain is the sum of all v_i plus the sum of u_i−v_i on the k assigned
placements. Every subset of that size is realizable by an order,
so the sum of the k smallest differences gives the exact minimum.
The largest k give the maximum. For the expected minimum under
a visible phase average these extrema over h. This min-after-draw
quantity can be strictly lower than the common mean. Subtracting
it from the fitted known-law optimum quantifies the loss to that
fixed benchmark. A comparator that also sees an order chosen as
a function of h could gain information, so the comparison makes
no optimality claim with enlarged observations.

## Charges and limits

The clock counts trusted, sequential session resets. It is not a
self-synchronization mechanism. A publicly observable discontinuity
retires the current arrangement. A missing or wrong echoed reset
also retires it. If the parties cannot even observe a gap, a
zero-byte agreement may silently diverge. Missing setup or reset
confirmation cannot authorize a purchase. A restarted session
must reload both tables and agree on a new phase or start a
common negotiated order. The envelope assumes a prior, ordered
session and common profile. Reset index fields are one byte per
direction for up to 256 deployments. The finite phase denominator
is at most 256 in this replay. A refreshed phase and echo cost
two bytes if piggybacked, eighteen with two dedicated writes.
A private draw per reset repeats these prices n times. The
deterministic zero phase needs neither. For a constant choice cold
setup can send the selected table only, including its own receipt.
A rotating bank must install both. Identifying the correct
deployment, verifying session membership, disseminating an
unavailable calendar and producing an independent draw are
outside this model. An exposed deterministic index derived from
a placement is not an independent draw.
