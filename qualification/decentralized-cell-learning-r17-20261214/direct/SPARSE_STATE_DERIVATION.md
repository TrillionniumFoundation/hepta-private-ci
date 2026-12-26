# Exact sparse binary moment updates: derivation only

This note does not implement or benchmark a new state. It identifies a
potential next step after the direct-candidate cost breakdown. The current
R17 A/B and Direct frozen programs remain unchanged. The counts below are
known-panel algebraic work counts, not measured CPU speedups.

## Exact sufficient-statistic identities

For a binary row x with support `S = {i : x_i = 1}` and label y, insertion
adds one to precisely the entries `G[i,j]` with `i,j in S`, and to precisely
`T[i,y]` with `i in S`. Deletion subtracts those same contributions using the
support and label saved at insertion. Algebraically,

\[
 \Delta G=\sigma\,1_S1_S^T,\qquad
 \Delta T=\sigma\,1_S e_y^T,\qquad \sigma\in\{-1,+1\}.
\]

Thus per-row moment updates require `s^2+s` contributing additions for
`s=|S|`, while reading and validating the original dense binary input still
costs O(d). A batch of n rows has O(nd + sum(s^2+s)) work plus identity
membership and owned-row storage. This does not justify dropping input
validation, identity checks or dense-to-support conversion from a benchmark.

Induction from `G=lambda I`, `T=0` proves exact equality to the dense Gram/RHS
after every accepted insertion and valid deletion. Before a mutation, the
entire batch must pass the same ID uniqueness, live-membership, binary input,
label and row-count checks. Deleted contributions must come from owned stored
rows, not mutable caller arrays or newly supplied labels.

## Integer range and storage

Within the existing profile, all off-diagonal Gram and RHS entries lie in
`[0,N]`, and every Gram diagonal lies in `[lambda,N+lambda]`, with
`N<=1,000,000` and `lambda<=1,000,000`. Valid insertions keep every prefix
within the row bound; valid deletions leave nonnegative contribution counts.
Each sparse addition/subtraction therefore stays within these same bounds,
well inside signed int64. This proof uses complete membership validation,
not an unchecked negative update or empirical overflow test.

A native owned binary mask needs one 64-bit word at d=62, or two at d<=128,
plus a label and identity bookkeeping. A dense int64 row payload has d words.
These are representation sizes only: actual container, allocator, hash-table
and alignment costs must be measured. Returning mutable diagnostic snapshots
must not expose live state aliases. No memory-usage reduction is claimed here.

## Observed support counts on the exposed panel

The 15,607 rows with the bias included have dimension 62. Support size ranges
from 3 to 21, with median 8. The complete one-pass insertion has:

| Quantity | Dense algebraic terms | Nonzero support contributions |
| --- | ---: | ---: |
| Gram | 59,993,308 | 1,218,599 |
| RHS | 26,126,118 | 133,043 |

The Gram term-count ratio is about 49.23 and the RHS ratio about 196.37.
Neither number is a wall/CPU speedup or a hardware instruction-count ratio.
Vectorization, packing, sparse scatter writes, cache behavior, validation,
membership and allocation can dominate. Complete withdrawal doubles both
term counts without changing either ratio. The exact counts and dataset hash
are recorded in support_counts.json.

Batch bitsets offer another algebraically exact option:
`Gram[i,j]=popcount(feature_bits[i] & feature_bits[j])`, with an analogous
feature/label intersection for the RHS. This trades packing costs for word
parallelism. Choosing sparse rows, bitsets or dense kernels requires a
separate protocol and measurement; the word width is not a measured speedup.

## What a future comparison must establish

A proposed state must match dense integer Gram/RHS at every tested version,
including duplicate-ID rejection before mutation, input alias mutation,
partial/full withdrawal, zero rows, all-one rows, dimension 128, coefficient
and label bounds, and the uint8 count-600 regression. The candidate and exact
certificate should remain fixed so that full-panel proposals, statuses,
accepted actions and refusal identities can be compared without conflating
state optimization with candidate changes. Timings must include conversion,
validation, membership and all storage costs. Independent reconstruction
must retain the declared timing boundary.

## Repeated copies in the Direct route

Current DIRECT_A obtains an owned moment pair for each fresh candidate and
the unchanged Engine A obtains another pair for its witness. This duplicated
copy is included in the measured candidate and witness phases. Existing
phase measurements do not isolate allocation/copy from conversion,
factorization, quantization or residual construction; they cannot support a
claim that copying is the bottleneck.

A possible future internal snapshot could own one Gram/RHS pair per version
and share it between candidate construction and the witness, while leaving
public diagnostic copies unchanged. Such a cache would need invalidation at
every state mutation and ownership preventing old snapshots from observing
later changes. Returning live mutable moment views would violate that
condition. No cache is implemented, and no gain is asserted before the
Direct breakdown and an independently reviewed comparison.
