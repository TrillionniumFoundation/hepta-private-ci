# From a confirmed product to the first failure

The setup measurement and pricing are two separate experiments.
The first uses synthetic public application names with a local peer.
The second uses existing response simulations, not the sockets, for
the 16 deployments or the separate original placement.

## Information requirement

If both a binary spending predicate and each of d choices can occur
in a fixed public context, distinguishing all pairs without increasing
the ordinary message width requires at least 2d legal alternatives.
Otherwise two pairs share a name and cannot elicit distinct behavior
from a deterministic receiver with the same prior information.
This bound applies to those fields with full Cartesian support. A
fixed balance, already-known id or unreachable state can weaken it.
It is not a lower bound on the distributed training problem.

In the synthetic catalogue the sender prepares one ordinary public
name and the peer locally prepares all 2d names for the same product
version and session number. Each maps to the complete ordinary
opening header. Duplicates are rejected. The peer receives a header,
locates the corresponding product, and gives those buffered bytes
to the ordinary consumer. The full receipt is required. This uses
the previous synthetic opening semantics and no new permissions,
authentication or live network. No distinct claim is made if different
parties give the *same* public name different meanings. They must
already know the product convention, bank, order of ids, width and
batch step. Changing these is an additional provisioning obligation.

The explicit controls retain ordinary names with a packed index
and spending flag, two public names with a one-byte explicit index
when needed, or one ordinary name with two amount bytes and an index
when needed. All added fields are sent alongside the initial write
and echoed. One periodic bank selection requires B alternatives for
the first deployment. A fixed pair remembers that selection, so later
deployments need the two spending labels only. A rotating scheduler
needs one of S possible continuation indices as well as the spending
flag. These handoff costs assume the party carrying the policy sees
the required confirmed decisions and transitions. If a fresh pair
has no way to inherit the state, the calculation does not apply.

Version mismatch or a missing echo after a complete received header
stops the product exchange before service. The attempt then costs
one header and one application write. If a complete reply was sent
but lost, both writes and both byte totals are charged instead.
Residual work uses ordinary broadcast and contributes zero relative
to itself. Failure of an ordinary fallback and real timeout costs
are outside the experiment.

## Prefix identity

Follow the uniform projection of the earlier work. Let p=k for
the history of eligible offers or p=m for the paid-double history.
Among n uniformly permuted positions choose the p relevant slots.
Consider a switch after T deployments. For a relevant slot with i
earlier relevant slots to occur at one-based time t and a total of j
relevant slots before the switch, its subset multiplicity is

    t ≤ T    C(t−1,i) C(T−t,j−i−1) C(n−T,p−j)
    t > T    C(T,j) C(t−T−1,i−j) C(n−t,p−i−1).

The three factors choose positions on disjoint segments. Impossible
counts contribute zero. Summing over i,j gives C(n−1,p−1). Divide
by C(n,p) and combine with the expected paid singleton income of
slot i under the projected law with j initial bits. This expectation
sums all candidate placements, physical response strings and bank
weights without releasing an unpaid answer. The unconditional expected
double income per deployment is (x/2−11m)/n. The resulting prefix
P_t is the expected full saving through the first t deployments at
zero opening surcharge. All P_n are compared with the previous exact
vectors, and all prefixes checked against full permutations on a
small synthetic instance. P_0 is zero.

## Aborting on mismatch

Write f for the sunk failed opening and q=1−u for independent
opening success probability. Assume independence of the full
response process, order and selected bank entry. Under the rule to
abandon this batch on first disagreement and fall back to ordinary
broadcast, the expected net at a given response law is

    q^n P_n + sum over t=0..n−1 of u q^t (P_t−f).

This is evaluated by backward polynomial recurrence. In particular
the final income never finances work after a failed prefix. For a
batch-wide mismatch with probability u at the very first opening,
expected net is (1−u)P_n−uf. This is a different model.

Every failed-prefix coefficient is checked strictly negative. For
P_n>0 divide by q^n on [0,1). Each u/(1−u)^(n−t) grows strictly,
so the discounted value decreases strictly from P_n to a negative
limit or minus infinity. There is a unique zero. Integer bisection
on a grid of denominator 2^32 brackets it, with the positive and
nonpositive signs then checked by independent fraction evaluation.
Take the minimum bracket over laws. For P_n≤0 report [0,0] to
indicate that even zero failure cannot deliver strict improvement.
The shared-failure threshold for positive P_n is P_n/(P_n+f).
These are conditional bounds under specified synthetic distributions.
Correlated task risk may invalidate them.

## Relative service versus risk of asking

Warm mandatory doubles alone earn x/2−11m at zero extra opening cost.
Any nontrivial follow-up loses expected income relative to that
control at the all-independent law. Its full net may nevertheless
be positive relative to ordinary broadcast. A cold bank of size C
including echo costs C or C+16 with dedicated writes for each new
receiver. With worst warm gain g>0 and independent law selection each
batch, strict recovery of one-time cost L begins at floor(L/g)+1.
A fresh scheduler every time without any reuse incurs L every batch.
Unknown additional setup cost R must satisfy R < bg−L for b batches.
Time measured on the host is not priced as bytes.
