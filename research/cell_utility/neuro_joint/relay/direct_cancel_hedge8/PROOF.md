# A weight calculable at the receiver

## Which evidence is sufficient?

Use the same binary support, priors and two hypothetical
laws as direct_cancel_prior_clock8. Let t be the receiver's
purchase count in one period, m the visible remote count,
u the sum of squared visible counts by remote owner, and
a the prior strength eight. Set T=a+t and V to the sum
of categorical variances at the prior mean. The local
posterior p_t and the pooled posterior p_n with n=t+m
are already computable from the original count packets.

Under the shared rate, p_n is the conditional mean. Its
advantage over p_t for unhalved Brier loss is

    G = V a m / ((a+1) T (T+m)).

Under independent owner rates p_t is the conditional mean.
The pooling penalty is

    H = V [a m + u + t m²/T] / ((a+1)(T+m)²).

These follow from the variance identities in the earlier
proof. For any weight b fixed by the appointment and
exposure schedule, the new report x=(1−b)p_t + b p_n
has shared gain (2b−b²)G and independent loss b²H over
local. This follows by squaring the distance to each
respective conditional mean and canceling the irreducible
conditional risk. Labels may change p_t and p_n. They
cannot change b for these unconditional identities.

Under a fixed common-model probability w the optimum in
this class is

    b* = wG / (wG + (1−w)H).

When the denominator vanishes both forecasts coincide.
Otherwise completing the square gives regret
(wG+(1−w)H)(b−b*)². In particular at w=1/2 and m>0,

    b* = a m (T+m) / [T (2 a m + m² + u)].

This is a precommitted interpolation, using no posterior
test for which population law holds. Mixtures conditioned
on observed label values are outside the comparison.
The result is exact in continuous probabilities. The
actual packet replay rounds only the final display to Q18.

## If only the total count is known

Every remote count is an integer between zero and eight.
If two counts are positive and below eight, move one item
from the smaller to the larger. The sum of squares strictly
increases. Iterating leaves at most one owner between zero
and eight. Therefore

    u_max = 64 floor(m/8) + (m mod 8)².

At fixed t,m the independent penalty H is nondecreasing
in u at every weight. Substitution of u_max into b*
maximizes the worst equal-mixture gain over this enlarged
exposure class. A particular appointment schedule might
constrain it further. The robust rule needs no identity
or per-sender disclosure. Its exact regret against the
known-u optimizer under the equal mixture equals

    (G+H)(b*−b_robust)²/2.

For t=0,m=2, remote counts (2,0) or (1,1) can deliver
identical category totals. Their u values are 4 and 2,
so the exact weights differ even with the same local
state. A receiver lacking the exposure schedule or an
extra statistic cannot in general recover the exact weight.

## Communication and arithmetic

A participant computes its own count squared per eligible
period. Disjoint sets can add these two statistics. In
each tree reduction, exclude the node's own count from its
final remote total. A complete tree pass has 14 directed
transfers on seven edges. The extension appends two
big-endian 16-bit unsigned values to the original response,
preserving its request, echo, count table and receipt.
A subtree total cannot exceed 8 × 8² = 512. Ten bits
already suffice per scalar, so the implementation has
slack. The explicit extension costs 14 × 4 = 56 more bytes
per exchange. The original 644-byte and extended 700-byte
exchanges run side by side for verification. Each alternative
is billed only for its own path.

A public period schedule determines u before any label.
In this case no extra fields are required. A bitmap alone
or the private upload of period information to the scheduler
does not expose other owners' period counts to each receiver.
Both cases charge the exact rule the extra fields. A separate
matched-fee diagnostic removes the charge differential.
No setup transfer or label enters a live network.

For weight P/D the local and pooled count rows x,y have
masses T,T+m. The mixed integer row is

    (D−P)(T+m)x + P T y

with mass D T (T+m). T≤16, m≤56, u≤448 and D≤71,680,
so multiplying that total by 2^18 remains below 2^45.
This covers intermediate nonnegative row products and
the display quantizer. Analytical expectations and exact
regrets use arbitrary-precision rational arithmetic.

The equal-mixture expected advantage of exact over robust
summed across billed appointments is the sum of regrets
above. For E actual exchanges, with no extra fee at public
setup and positive E under the paid extension, the latter
is justified by this criterion exactly when the byte price
is below total regret divided by 56E. Equality breaks even.
When there are no exchanges both approaches coincide.
The corresponding realized comparison uses the sum of
Q18 loss differences on that same scoring set, which may
have either sign.
