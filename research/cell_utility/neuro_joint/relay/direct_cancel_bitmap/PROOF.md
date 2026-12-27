# What a category bitmap can recover

Work per category and period. A key is a flight number and date.
Its category is fixed by the immutable public snapshot. Party i
counts each key once. Let S be the sum of counts in a subtree
and D the unknown number of unique keys. If S exceeds m discard
the map at that node. S never decreases when a child is added,
so no ancestor with S at most m ever needs a dropped map.
An empty child contributes the zero mask. Inductively, the
shared map at any eligible node is the exact OR of the bits
from the pooled distinct keys. The implementation also checks
this independently at the root on every fitted shared map.

Let B be the number of set bits and n the number of parties.
A key occupies exactly one bit and contributes to at most n
party counts. Thus

    max(B, ceil(S/n)) ≤ D ≤ S.

The raw control returns this lower bound. Suppose each distinct
key independently chooses a uniform bin. For any bin the
probability of remaining empty is ((m−1)/m)^D. Summing indicators
gives expected occupancy µ(D) = m (1 − ((m−1)/m)^D).
This function strictly increases for m > 1. Search the integer
interval above for the first value meeting or exceeding B,
clamping to S if none does. It and its predecessor clipped to
the lower bound contain a minimizer of |µ(D) − B|. Fraction
arithmetic resolves exact ties in favor of the smaller value.
The approximation has no unbiasedness or worst-case accuracy
guarantee. In the scoped control the same key at two parties
can occupy different bins, so the lower bound need not hold
for the actual global distinct count. The control tests what
happens if cross-party key identity is lost.

Bounds alone do not identify D. Two parties each reporting a
single key in one bin could have observed the same key or
different colliding keys. Their transmitted counts and bits
coincide while D is one or two. Even an exact count can
increase held loss. For one non-exempt leg with true label
decline, two local entries for the same available leg give
decline probability 3/5. Deduplication with a unit pseudocount
per class gives 2/4. The correct count increases Brier loss
from 6/25 to 3/8.

## Byte accounting

In a fixed synchronized tree with a pre-agreed m, map number,
mode and field order, each upward transfer has a four-byte
request, four-byte echo, 34 count bytes, m/8 bytes per active
field and four-byte acknowledgment. Each downward transfer
carries just the ordinary 46 bytes. If K maps are transmitted
over all upward edges, the bill is 92(n−1) + K m/8. Maps
later discarded by a parent still contribute. Traffic is
identical for all map numbers and modes at a given width since
eligibility depends only on counts. The codec assumes 16-bit
counts, valid periodic keys and reliable in-order transport.
Its measured bytes describe serialized application frames.
It omits negotiated metadata, transport and retransmission.

A sparse sketch can disclose membership. Only public simulator
observations are used here. No masks or record keys are
published, and no property of a hash beyond deterministic bin
assignment is required for the accounting or equivalence checks.
