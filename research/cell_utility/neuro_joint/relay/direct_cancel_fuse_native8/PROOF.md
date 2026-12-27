# Identical bounded receiver operations

The six input words are the prior first-class count A in
{4,6,7}, local total t and first count c, remote total m
and first count d, and the other supported category s in
{1,2}. The first category is always zero. Enforce 0≤c≤t≤8
and 0≤d≤m≤56. Across all legal fields the domain has
3 × 45 × 1653 × 2 = 446,310 tuples. A particular trace
uses only a subset. All buffers use the host's little-endian
layout. Both implementations reject input width other than
24 or output capacity below 56 with code 102. Invalid fields
return code 100 before any output. The caller supplies valid
nonoverlapping buffers. Neither implementation needs scratch.

Write x=A+c, T=8+t, B=T+m and

    u = 64 floor(m/8) + (m mod 8)²,
    K = 16m + m² + u + [m=0],
    P = 8m B,
    D = T K.

Then P/D is the conservative remote weight in
direct_cancel_hedge8. When m=0 the harmless extra one in K
gives an exact zero weight with positive denominator.
For m>0, D−P = 8Tm + (T−8)m² + T u is nonnegative.
The direct first-category numerator and denominator are

    Z = (D−P) B x + P T (x+d),
    W = D T B.

Dividing through by B and canceling common terms gives

    Z/B = (D−8m²) x + 8m T d,
    W/B = D T.

The difference D−8m² is nonnegative since T≥8. The direct
form is a convex interpolation of probability rows, so
0≤Z≤W. The largest W is bounded by 71680 × 16 × 72.
The display numerator 2 × 2^18 × Z + W fits below 2^46,
and all checked intermediate products fit in unsigned 64
bits. Class zero receives floor((2QZ+W)/(2W)) with Q=2^18.
This is equivalent to distributing the single missing unit
to the larger remainder and breaking a tie in favor of the
first class. The remaining mass goes to s. Both forms emit
the same three displayed values and P,D,T,u in order.

## What can amortize?

For comparison A against B let S denote measured setup time
of A minus B and d denote per-call time of B minus A.
Under a fixed marginal-cost assumption A is faster precisely
when N d > S. For d positive the first winning positive
count is max(1,floor(S/d)+1). For d zero only negative S
gives an advantage. For d negative, negative S permits a
transient advantage for N<S/d. A nonnegative S gives none.
Report both compiled traversal and scalar Python-call versions.
Include HIA pinning, code generation, compilation and load
for standalone builds. Source generation for the prewritten C
reference is zero. Shared loop setup cancels between compiled
arms and is absent on the scalar path. Conversion and prepared
buffer costs are common to both prepared versions. The
scalar path packs and verifies each row during the clock.

This is a sensitivity calculation from medians on this host.
Compilation order, scheduling noise, instruction caching,
comparison checks and language boundaries can all affect it.
The scalar clock includes reference-byte checking. Preparing
the trusted expected values is measured separately. The
offline full-domain audit and replay establish equivalence,
without being treated as per-customer charges. Running the
script itself pays those verification costs.
