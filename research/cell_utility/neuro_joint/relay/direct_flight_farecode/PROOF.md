# Exact alphabet capacities and a public debit

## Independent price prefix

A support-only frame is unchanged. For nonempty price updates use
first bytes 233 through 254. Price prefixes must be independently
self-delimiting. Reserve the entire 255 subtree. The prefix must
identify every nonempty subset of at most eight of the 384 slots and
its labeled prices. This allows all corrective messages and one
private proposal per host. Tighter restrictions such as only one
bid, dependence on the support suffix or a known count have different
limits.

Let M = 65536, and let B denote the number of short values per slot.
A party with n travelers has the B exact totals n x for x in
0..B−1. A short frame with m entries has

    S_m = choose(384,m) B^m

possible labels. If arbitrary 16-bit totals must also be covered,
the additional number of escaped frames is

    E_m = choose(384,m) (M^m − B^m).

Every short frame is allowed c m bytes, and each escape 4m bytes.
Counting depth-32 leaves below distinct byte prefixes gives

    sum_m [S_m 256^(32−cm) + E_m 256^(32−4m)] ≤ 22 · 256^31.

Set E_m to zero for short-only codes. Shorter strings cannot improve
this feasibility bound. It is also sufficient. In increasing order
of code length, give each class consecutive free prefixes. The count
of leaves used by shorter or equal codes is always divisible by the
subtree mass of the new class. Thus no boundary rounding is needed.
Every used prefix tells the receiver how many bytes are required
before support. The integer checks in codec.py prove feasibility
and failure at the next alphabet. Increasing B strictly increases
the sum as c is less than four.

| Contract | c | Largest B | Capacity fraction rounded |
|---|---:|---:|---:|
| Short only | 3 | 3602 | 0.999883 |
| Escape for any 16-bit total | 3 | 3377 | 0.999856 |
| Short only | 2 | 14 | 0.994679 |

## Invertibility

For increasing slot numbers s_j, zero based, use the colex rank
sum of choose(s_j,j), with j beginning at one. Splitting subsets
by the largest slot yields the usual greedy inverse. For a fixed
subset use base B for short digits. For an escaped tuple, partition
by j, the number of short entries before the first nonshort one.
Block j has B^j (M−B) M^(m−j−1) tuples. Use the short alphabet before
the first exception, enumerate nonshort totals at the exception
and use unrestricted totals thereafter. For group size n the
nonshort totals below nB are B groups of the n−1 values immediately
above each allowed multiple, and the remaining totals are consecutive
from nB. Both choices of n, one and four, fit. A nonmultiple of four
is therefore representable in the wide path.

## Decisions and costs

A price upper bin U with x ≤ U can only support a purchase when
U < the actual direct fare. Hence every purchase still has a cheaper
concrete witness. Rounding may remove such opportunities. It can
also free permissions for different later opportunities. Use a new
meter on each trajectory and apply rounding after the earlier local
relevance decision. Never turn the upper limit into a paid fare.

If a endpoints are authorized, the maximum spend is 7ac for a
per-entry limit c. With s>0 distinct improved slots at the root, each
new slot requires at most seven price records including one winning
upload if nonroot. Extra losing uploads cost at most (a−s)c, giving
the public debit (6s+a)c. With s=0 all proposals were empty since
every sent price strictly improved on the previous table. The debit
is then zero. For escaped frames use c=4 from the start, even when
the sender expects to use only short records. All peers see the
same changes under reliable full support publication. No peer can
spend savings inferred from another link's private frame length.
