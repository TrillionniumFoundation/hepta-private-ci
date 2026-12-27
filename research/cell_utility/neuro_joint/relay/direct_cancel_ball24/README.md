# Fixed frames for every assignment of the archived observer sets

The earlier signed 24-bit fields can occasionally require
an extra 45 bytes per panel. The new codec is lossless over
the certified input range and fixes the serialized application
cost below even the previous unexpanded bill. The guarantee
uses the already published histogram. A deployment without
a trusted bound would need to negotiate one, or retain the
old variable-width protocol.

| Cells | Up payload | Down payload | New total | Old range | Saving |
|---:|---:|---:|---:|---:|---:|
| 8 | 16 | 14 | 476 | 644 | 168 |
| 32 | 24 | 14 | 2,356 | 2,852–2,897 | 496–541 |

All counts are bytes. Each direction has an additional seven
header bytes and twelve for request, echo and confirmation per
edge. The downward side packs the same nine clipped counts
as a base-3,321 integer. Its alphabet needs 106 bits. Each
node recovers the same table. The encoder assumes a pre-agreed
contract and mode. This change applies to the controls too.
It cannot improve any Brier score or rescue a method that
loses to the same-cost baseline.

## Certified input range

The direct_cancel_repeat_cov24 recursion actually bounds a
whole vector's L1 norm. A key contributes in one of the nine
categories, so summing the absolute local contributions over
keys bounds that norm. For eight Cells every subtree has norm
at most 34,288. For 32 Cells a subtree not containing all six
observers of the rare key at a single Cell has norm at most
3,334,308. Otherwise subtract −27,734,490 from its one
exceptional field to get a residual with norm at most
30,174,136 − 27,734,490 = 2,439,646. All stated control rules
at 32 Cells fit the ordinary range.

Thus the 32-Cell alphabet is enclosed by one ordinary integer
L1 ball and nine translated balls. The exceptional coordinate
is below −2^23 and the other coordinates fit the ordinary
range. This identifies the component uniquely. A vector beyond
the represented contract is rejected. The input cannot be
silently wrapped. A matched protocol may separately fall back
to the earlier representation. No fallback is needed for any
placement of these archive observer sets.

## Encoding

For d coordinates and radius B the number of integer points is

    M(d,B) = Σ_{k=0..d} choose(d,k) 2^k choose(B,k).

Choose k nonzero coordinates and their signs. In index order
the k strictly increasing cumulative absolute magnitudes form
a k-subset of 1 through B. Their first differences give the
inverse map. Rank this subset by summing choose(s_j−1,j) over
the cumulative values s_j, with j starting at one. To see why
this is a bijection, group subsets by largest element. For a
largest element s, exactly choose(s−1,k) subsets have smaller
largest element. Apply the same grouping to the remaining
k−1 elements. The decoder uses binary search in each group.

Concatenate the classes by k, support mask order, sign mask
and magnitude rank. For the translated balls, concatenate the
ordinary ranks and then the nine residual alphabets in position
order. Eight Cells need 127 bits for the enclosing alphabet.
For 32 Cells, M(9,3334308)+9M(9,2439646) needs 187 bits.
These are exact widths for the enclosing alphabets. Some vectors
within them may be unreachable for these particular tasks.
Fixed-width optimality for the actual archive is unproven.

## Checks and boundary

V8 verified the rank and inverse on 3,584 small signed vectors,
dimensions one to four and radii zero to six. It rejected unused
ranks and invalid lengths, then exercised 2,172 transfers in
42 synthetic pilot placements. Synthetic keys have the exact
published observer histogram. One arrangement splits the
six observers. The others place all six together at each tree
node in turn, verifying the earlier nine-byte expansion on every
affected upward edge. The new fixed frames recover all partial
sums and final entries exactly. These are local array transfers
with no network timing, raw archived keys or human activity.

With price 0.00001, the savings per panel are 0.00168 at eight
Cells and 0.00496 to 0.00541 at 32. Additional CPU, negotiation
and latency costs must fit those margins. Big-integer searches
are likely more expensive than fixed-field moves. There is
no measured end-to-end speed claim.

From research/cell_utility the same V8 check can be run in Node.

```sh
r=neuro_joint/relay/direct_cancel_ball24
node "$r/codec.cjs" | cmp - "$r/results.json"
```
