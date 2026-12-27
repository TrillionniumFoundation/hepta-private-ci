# Exact marginal admission using bounded integer comparisons

Use direct_cancel_delivery's three service assumptions, reliable first
read and fresh concealed follow-up. In its notation let L be a common
denominator for A, U and F. Write them as a/L, z/L, h/L. Use raw
counts u,n,c over the least common denominator b for the three buyer
probabilities and k for the number of feasible answers. Write

    J = (b-u)²+n²+c²
    K = h J + (r-1) z b² - r a b²
    Y = 2k(r-1),   V=Y L b²
    M = Y L b u

For r=1 compare L times the least integer loss with z b², strictly.
Otherwise reject nonpositive K. The rational constructive shift from
the prior proof is W/V, with W=min(M,(k-1)K). Accept precisely when

    k W (2M-W) > (k-1) z (Y b²) V.

This identity follows by multiplying the previous exact threshold
by (k-1)V². All signed tests are nonnegative comparisons before
subtraction. Strict equality rejects. A local implementation need
only calculate price data at the buyer. The shifted forecast can
remain a pair of numerator and denominator until the reply arrives.
No new reads, remote price discovery or hardware speed are assumed.

## Bounded alternative

Let D=4096. Envelope each exact count as an interval of width at most
one at scale D by rounding outward, with an exact upper whenever the
remainder is zero. For any current answer, its lower integer squared
loss adds the squared lower coordinates for all other labels and
(D-upper)² for its own label. Reverse the bounds for its upper loss.
Round z D²/L and a D²/L outward. Bound h J/L at scale D² with the
same directed rounding on the loss interval. In K use all lower
terms in the positive summands and upper terms in the negative one
for a lower bound, and the reverse for an upper bound. Clamp both
to zero before use.

The maximal threshold test in direct_cancel_delivery reduces to
g(q,min(q,T))>U. The function is nondecreasing in T and in q
when T is nonnegative. In the saturated region it is proportional
to q². Else it is linear and nondecreasing in q, and increasing
up to T=q as a function of T. An affirmative comparison using only
the lower q,T and upper U therefore gives a valid constructive
shift even for the unrounded forecast. A failed comparison using
upper q,T and lower U rules out the family. The two tests bracket
the exact test. Remaining cases require direct arithmetic or a safe
refusal. The acceptance shift in the lower test can be smaller than
the full precision witness, so only the decision must agree.

## Resource contract

The diagnostic computes arithmetic in Python integers and records
the widest intermediate each path would require as unsigned
magnitudes. The positive pieces of K are compared before subtraction.
No discarded overflow is allowed to influence a decision. Bounds
include all products and sums as evaluated after the buyer supplies
the reduced common-denominator probability and fee tuples. Conversion
from those tuples into intervals is counted for the envelope. Exact
rational generation of priors and tuple normalization at the source
are outside this gate budget and timed separately. This is a work
profile of the local arithmetic, not a native fixed-word implementation.
With a cap, direct evaluation above the cap is unresolved. The hybrid
attempts the envelope first, then retries using direct integers on
ambiguity or on insufficient width. If neither completes it rejects.

At most one extra application request is reserved on acceptance. Its
price p is paid on attempt and the baseline retained on failure.
For the selected exact constructive shift the minimum conditional
expected net improvement J_min over all remaining assignments and
allowed response rates is also the strictly exclusive ceiling on
an extra unconditional fee, if the rule keeps the same forecast and
the service assumption is unchanged. Its sum is not a transferable
credit across users. No actual monetary unit is inferred.
