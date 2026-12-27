# The variance price of an unbiased count without key exchange

This is a deterministic follow-up to the published observer
histogram in direct_cancel_occurrence24/fit.json. It uses no
held scores and no individual key or account. The stochastic
claims below assume independent uniform assignment of accounts
to N Cells. They do not describe guaranteed behavior of fixed
archived placements.

## Uniqueness and covariance

A key belongs to k distinct observing accounts. Consider a
symmetric additive estimator summing the same function g of
the local observer count at each Cell, with g(0)=0. Requiring
unbiased recovery for every k from 1 through K forces

    N Σ_{j=0..k} choose(k,j) N^(−j) (1−1/N)^(k−j) g(j) = 1.

The coefficient on g(k) is N^(1−k)>0. Hence this triangular
system has at most one solution. The companion first-moment
proof exhibits g_N(v) = (1−(1−N)^v)/N. No alternative within
this class can reduce variance and remain unbiased for all
these multiplicities. This restriction leaves room for biased
estimators, cross-Cell key exchange or other information.

For observer sets A and B let k=|A|, h=|B|, c=|A∩B|. For a
positive integer r let T_r(A) be the count using g_r in place
of g_N. Set a_r=1−r/N, b=1−(r+s−rs)/N, d=1−(r+s)/N. Then

    Cov(T_r(A),T_s(B)) =
      N/(rs) · a_r^(k−c) a_s^(h−c)
      · [b^c + (N−1)d^c − N(a_r a_s)^c].

Use 0^0=1. For a product of the two power terms the nonshared
observers contribute the two outside factors. For one shared
observer the expectation is b if both powers refer to the same
Cell and d for distinct Cells. Multiplying across independently
assigned observers, summing N equal and N(N−1) unequal index
pairs and subtracting the product of the means gives the
formula. The expression vanishes for c≤1.

At r=s=N it also vanishes whenever A differs from B, including
overlapping but unequal sets. This is uncorrelatedness, with no
independence conclusion. Identical sets produce identical errors.
If m_A keys have observer set A, the variance of the estimated
total across all fields before clipping is exactly

    Σ_A m_A² V(|A|),  V(k) = ((N−1)^k+(N−1)(−1)^k)/N.

Writing H_k = Σ_{|A|=k} m_A, the published histogram gives
Σ_k H_k V(k) as a lower bound and Σ_k H_k² V(k) as an upper
bound. This uses m ≤ m² for nonnegative integers and the
nonnegativity of the cross terms in the square. The tables
do not identify the exact variance without observer-set
coincidences. Individual category errors after clipping and
task losses require their own analysis.

| Cells | Variance lower | Variance upper | One six-observer key alone |
|---:|---:|---:|---:|
| 8 | 32,669 | 2,171,351 | 14,707 |
| 32 | 30,172,517 | 61,185,599 | 27,734,491 |

The histogram H for k=1 through 6 is 1960, 448, 124, 18, 2, 1.
That single high-multiplicity key has all six accounts placed
in the same Cell with probability 1/N^5. Across 16 placements
the union bound at N=32 is 16/33,554,432 even without assuming
independence between the placements, provided each follows the
stated model. Failure to see the rare event in 16 trials would
give little information about the second moment.

## When the archived signed frame must expand

For any placement, any subtree and a key with k observers,
bound its absolute contribution by a recursion. Set F(0)=0 and

    F(k) = max(F(k−1), max_{1≤j≤k} (|g(j)| + F(k−j))).

One observer may be outside the subtree. Otherwise remove a
nonempty local group and use the triangle inequality. Multiplying
by H and summing bounds every transmitted field simultaneously
without needing to know which category contains the key.

Every tested method at eight Cells and every method except the
full correction at 32 fits signed 24 bits on every placement
of this fixed archive. For the exceptional method, excluding
an unsplit six-observer group gives a bound of 3,334,308 on
the absolute field value. If the six are colocated at a single
Cell, their contribution is −27,734,490. Even adding every
other key at its maximal absolute value gives at most
−25,294,844 for the affected field wherever the whole Cell
contributes. The absolute bound is 30,174,136, so four signed
bytes suffice. This forces the category to clip to zero at
the root. No other category requires expansion.

The upward path from that Cell to the root, and only this
path, therefore needs one additional byte in each of nine
fields. A root-local collision adds no transmission. If the
key is absent from a directional panel, that panel pays zero
extra. The full panel and exactly one of the separate directions
contain it. In the fixed 32-Cell binary tree the maximum extra
bill per affected panel is 45 bytes. The sum of depths is 103.
Under the assignment model the chance that all six land at a
given node is 1/32^6, giving expected extra bytes 927/1,073,741,824.
A small expected fee does not make the underlying count stable.

## Reproduction

A V8 run checked 299 covariance identities by enumerating all
assignments of two observer sets of size at most three at two
and four Cells, plus the triangular coefficients and archive
bounds by exact integer arithmetic. The script uses the earlier
training histogram only. The Node.js entry point supplies those
same bytes. From research/cell_utility run

```sh
r=neuro_joint/relay/direct_cancel_repeat_cov24
node "$r/proof.cjs" | cmp - "$r/results.json"
```
