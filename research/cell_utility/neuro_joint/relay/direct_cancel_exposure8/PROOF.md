# Exact risk of an exposure schedule

## Conditioning

Hold the previously acquired pilot, the order of all demand
keys, their period labels, owner assignment and the healthy
delivery schedule fixed. Predictions do not determine which
observations are bought. Each status arrives after local
prediction. Prior observations from distinct owners are
disjoint because ownership is by flight number and each
number-date pair occurs once. Outcomes are immutable in the
archive. The following random laws replace that observed
sequence for diagnostic comparisons only.

For one period let owner i have N_i one-hot labels with mean
q_i and total categorical variance V_i=1−||q_i||². A receiver
r sees l_i local or remote observations from that owner before
its own next task. Thus l_r<N_r, and 0≤l_i≤N_i elsewhere.
The receiver's own count includes all earlier local tasks in
the period. For other owners count only their last delivered
cumulative prefixes. Put t=sum l_i and let p be the pilot mean
with effective strength a. The displayed model before Q18
rounding is (a p+S)/(a+t), where S is the sum of those t
observations. Write Y for the next task's one-hot label.

## Stratified sampling

Independently and uniformly permute the labels within each
owner and period. For two distinct positions of owner i,
the trace of their cross-covariance is −V_i/(N_i−1).
Indeed, covariance of one position with the fixed total
vanishes. It equals the position's own variance plus N_i−1
identical off-diagonal terms. Let H_i=V_i/(N_i−1) when
N_i exceeds one, otherwise take H_i=0. A singleton always
has zero variance. Empty strata supply no observations and
can never be targets.

The mean of S is u=sum l_i q_i. Summing both diagonal and
off-diagonal terms gives

    tr Var(S) = sum_i l_i (N_i−l_i) H_i,
    tr Cov(S,Y) = −l_r H_r.

The second term uses the actual target owner's prefix. It
would be incorrect to replace l_r by the total number t of
visible samples. Expanding the square gives the expected
unhalved Brier loss

    V_r + ||(a p+u)/(a+t) − q_r||²
        + tr Var(S)/(a+t)² + 2 l_r H_r/(a+t).

For random permutation over the entire period combine all
owners into one stratum. For independent draws from its
empirical distribution replace tr Var(S) with tV and set
the covariance term to zero. Neither assumption is required
for reporting the actual archived scores.

## Uniform-law thresholds

When there is just one target distribution, put D=||p−q||².
For independent draws take d=D, v=V. For a permutation of
N entries take d=D−H and v=V+H, H=V/(N−1) for N>1.
The exact pre-rounding risk reduces to

    R(a,t) = v + (a² d + t v)/(a+t)².

This follows by collecting the two finite-population terms
from the preceding display. The correction d can be negative.
It should never be clipped. Comparing a smaller strength a
to b and comparing a local count t to a larger delivered
count u gives

    R(a,t) − R(b,t)
      = t(b−a)[(a+b+2t)v − (2ab+t(a+b))d]
        / [(a+t)(b+t)]²,

    R(a,t) − R(a,u)
      = (u−t)[a²(2a+t+u)d + (tu−a²)v]
        / [(a+t)(a+u)]².

At t=0 strength has no effect on the initial mean. For
0<a<b and t>0 lowering the strength helps exactly when
(2ab+t(a+b))d > (a+b+2t)v. Extra synchronous observations
help at u>t exactly when the second bracket is positive.
The product test avoids division by zero. With zero noise
and nonzero shift, even one observation helps. With a
perfect prior, positive noise and independent draws, the
first few observations can hurt. At a=8 and d=0 the change
from t=4 to u=16 has zero expected benefit, and the change
from 0 to 1 is harmful. Under the stratified model owner
means need not agree. Use the original full expression there.

## Verification and totals

The pilot and period counts are integers. All means,
variances and cross-covariances are represented on a common
integer denominator divisible by each positive N_i² and
N_i²(N_i−1) for N_i>1. A separately expanded ratio check
verifies the two uniform-law differences at each actual
exposure before rounding. For every event store the floor
of each expected loss in units 10^−12. The total is between
the sum of floors and that sum plus the number of events.
Endpoint gains use outward subtraction. The clock is also
checked against the previous purchase, receiver and traffic
commitments. Small examples enumerate the full draw laws
directly.

Each coordinate changes by at most 1/Q under Q18 largest
remainder, Q=2^18. Factoring the squared loss difference
gives an upper bound of 4/Q since the two probability vectors
each sum to one and the target contributes two. For paired
gains add at most 8/Q per task. Moment intervals describe
unrounded predictions and list this separate display allowance.
The observed service ledger instead uses the exact archived
Q18 losses with no such allowance.

## Realization and payment boundary

A released status contributes to seven receiver-specific
cumulative counts on the first completed exchange after
purchase. Count each such source-target pair once, even
after retransmission within later totals. At any target and
period, the maximum visible prefix over its remaining
forecasts identifies exactly the remote statuses used at least
once. The union over other targets is the maximum of those
prefix lengths. An increment in a period with no later query
at any other owner remains unused. These counts describe input
use. They do not imply positive individual marginal value or
the ability to skip an entire shared packet.

Conditionally award one service unit per point of 2 minus
unhalved Brier at a confirmed prediction and its observation.
With m such tasks and total loss L, gross units are G=2m−L.
If offered b units of value per service unit, total cost C
is covered at b≥C/G for G>0. A synchronized candidate relative
to a same-prior local comparator has additional B bytes and
gross difference Δ=G_sync−G_local. At positive byte price P
and equal acquisitions, its incremental net value is

    b Δ − P B.

For B>0 and Δ>0 the minimum covering payout is P B/Δ.
At b=1 the strictly profitable byte range is 0≤P<Δ/B.
If Δ≤0 there is no profitable nonnegative byte price. This
condition applies to the joint scheduled stream. A separate
seller attribution rule or payment guarantee is absent.
No value is credited for unobserved outcomes or hypothetical
laws. The archive supplies no evidence of willingness to pay.
