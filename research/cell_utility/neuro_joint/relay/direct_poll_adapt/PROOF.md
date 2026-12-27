# Adaptive decisions with a matched likelihood model

Use this derivation only if the prior two controllers give the
verified log channels in channels.py. The incoming response sequence,
the chosen actions and the actually read byte are available to the
receiver. The final bill and hidden terminal reward are excluded.
Both controllers then have a rare and common passing log with
probabilities 1/5 and 4/5 under a fully shared campaign, plus
possible nonpassing logs under alternatives. For effective class
zero probability t, the respective passing probabilities are

* W gives t/5 and 4/5.
* H gives t/5 and (3+t)/5.

The omitted mass is detected disagreement. Both probabilities are
nondecreasing functions of t. Even with adaptive choices, the
probability of every particular passing sequence is therefore greatest
at the boundary T=144/151 among t<=T. This uses iid campaigns from
one fixed law and a fixed controller acting before the next observation.
Private coins can be conditioned on. The conclusion need not extend
to a different observation channel, including terminal feedback.

## A strict horizon bound

Write A for the count of rare passing logs, B for the number of
common H logs and K for the number of H choices, all under the fully
shared law. For any fixed horizon N, including adaptive random choices,

    E A = N/5,       E B = (4/5) E K.

Every compatible sequence must pass since perfect acceptance at the
shared law is required. At the boundary, its likelihood relative to
the shared law is T^A R^B with R=(3+T)/4. Effective class mixtures
within the other four classes do not change this ratio. Hence even
a randomized policy has false approval probability at least

    E[T^A R^B] >= T^(N/5) R^(4 E K/5).

This is Jensen's inequality for the convex exponential. Shared net
gain in milli-successes is 7N - 12 E K. If strictly positive then
E K < 7N/12. Since 0<R<1, level alpha requires

    (T^3 R^7)^N < alpha^15.

Products of exact integers certify the first N meeting this strict
inequality. This is a lower bound for the two available probes,
even with a richer memory of all their prior passing logs. It does
not apply to different probes or a tester permitted to fail under
the shared class.

## An integer scheduler

Maintain state S=4A+B initially zero and a one-based ordinal i. Before
seeing campaign i choose H when 15S < 19i + offset and W otherwise.
A rare log adds four, a common H log adds one and a common W log adds
zero. Reject mismatches. After rejection no further evidence is needed.
A fixed-horizon implementation can ignore the rest of the logs.
The factor four approximates the ratio of logarithms in the bound.
The target slope 19/15 is the mean step at E K/N = 7/12. The offset
was explored on this synthetic channel. The first trial uses -30.
No floating estimate enters the certificate.

For each completed prefix sum its shared integer mass with denominator
5^i, and separately its alternative passing mass with denominator
755^i. The rare branch factors are 1 and 144. The common factors
are 4 and either 604 or 597. At a state where H is chosen add its
shared probability to E K. Paths with equal state can be merged
because all future actions depend only on this state and ordinal.
Matching the bound with any feasible offset proves horizon optimality.
The search does not maximize expected gain subject to that horizon.
Table distribution and hidden source setup are excluded by design.
