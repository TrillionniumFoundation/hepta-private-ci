# A count-dependent exact representation

Write n for the number of changed directions in a 128-direction
table. The positions x1 < ... < xn, numbered from zero, have
colex rank sum of C(xj,j) for j=1..n. Split the subsets by their
largest position m. Exactly C(m,n) subsets end before m. Within
the remaining block reduce to n−1 positions below m. This proves
the rank recurrence and its inverse by choosing the largest m
with C(m,n) ≤ rank. A seven-valued digit at each changed position
identifies the nonempty three-bit difference. Appending these
digits in increasing position order gives exactly N = C(128,n)7^n
distinct states, including N=1 for n=0.

For a fixed n and c one-byte descriptors reserved for it, a body
of L bytes can distinguish c × 256^L alternatives. L must make
that product at least N, and Euclidean division by 256^L
attains this bound. The quotient selects a descriptor and the
remainder supplies the body. The receiver knows n and L before
reading the body. A quotient and remainder outside the valid
range are rejected. If L=48 and only one descriptor is used, the
raw 384-bit difference is also admissible. Validate n on that
path.

For one descriptor per n the necessary L is at most the smaller
of 48 and ceil(10n/8). Indeed the changed table is a 384-bit word
and n ordered ten-bit records are another injective representation.
Using w extra descriptors cannot increase L. To reduce L by one
when L>0 the required total is ceil(N/256^(L−1)). There are at
most 128 descriptors available to any one n after leaving one
for each other n. A reduction by two bytes would need more than
256 descriptors. Sequentially grant the cheapest required number
for a one-byte reduction if feasible, in ascending n order, with
one tag already committed per n. This lexicographically minimizes
the vector of worst-case body lengths ordered by n within the
class where the descriptor alone reveals n and its fixed body
length. The proof fixes the optimum for one n without wasting
any descriptor needed later, then repeats for the next n. This
does not prove optimal mean code length, optimality for mixed
counts within a tag or an entropy bound on the observed stream.

The mask semantics and protocol assumptions are exactly those of
the [common-base proof](../direct_flight_delta/PROOF.md). The
eight-cell reducer learns no missing prices or independent outcome
labels. Byte monotonicity is preserved on each link because each
difference mask needs at most as many body bytes as the previous
ten-bit representation. Processing time may increase.
