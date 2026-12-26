# Exact fields, count limits and delivery constraints

For a given buyer the paid replay has at most one eligibility check
per date. Its report has b ≤ 12 entries, including those with a
local alternative. Map (batch, slot, local) to

    (384 × batch + slot) × 2 + local.

The batch lies in 0..575. The result needs 19 bits. A hidden
decrease is indexed by publication t in 1..144 and slot k in
0..383. Its absolute index (t−1) × 384 + k fits 16 bits.
The terminal publication has no price updates. On each date the
first publication cannot hide a quote because no public price
exists to suppress it. Hence h ≤ 12 × 10 × 384 = 46,080 hidden
changes per peer. The message with the same kind and sender
appears once on a dedicated reliable channel for this session.

For a compact report choose w in 1..4 bytes, the minimum sufficient
for the largest represented unsigned price, with one byte for
zero or the empty report. A fixed-width control uses w=4. The
first byte is

    4 × (13 × (w−1) + b) + min(h,3).

The maximum code is 207. Decode the header by successive integer
division with remainder. A last field 3 announces a following
two-byte h of at least three. That word suffices by the count
limit. Each record concatenates its index and price. Only the
last byte may have unused trailing bits, which must be zero.
Dates and keys must be ordered and unique. Values at or above
the missing-price sentinel, noncanonical widths and lengths are
rejected.

## Alternative index and value

A suppressed price x obeys public_old ≤ x < 2^32−1. There is no
eligibility for suppression without a prior public price. Construct
a sorted directory at both ends containing every (t,k) with a
finite public price before publication t on its date. The first
and terminal publications are excluded. For M entries a valid
rank needs d = ceil(log2 M) bits for M > 0, with no bits when
M=1 and no hidden items permitted when M=0. Thus d ≤ 16.
One control uses this index and absolute prices. The context
version represents x−public_old, which is nonnegative and no
larger than x. Reversibility follows from a common directory,
valid rank and the original public price.

Every public improvement is either a proposal the recipient
already sent at the winning price or is delivered to it as a
reply. Thus all peers reconstruct the same public history on
successful ordered delivery. Rebuild each peer's directory
independently using only its own bids and replies. A packed
representation of a directory uses six bytes per potential entry
for the absolute key and price, excluding object overhead and
index acceleration. This charge is local storage. No directory
is sent by these schemes.

**The shared context is essential.** Consider two equally sized
directories with a single entry for different slots, each with
public price 50. A rank-zero response with represented difference
10 decodes to price 60 for different slots with no malformed bit.
Keeping the slot but changing the previous public price to 40
also changes the decoded price. Agreement cannot be inferred
from frame length. With gaps, expiry or uncertain matching state,
use the absolute form under a separate agreed mode. These tests
assume the clean common session and do not estimate recovery cost.

## Application bytes

Both inquiry and receipt remain two bytes each. Per link the old
two complete reports cost 12+8(b+h). With one inquiry and the two
old counts this becomes 8+8(b+h). A compact combined pair of reports
costs

    5 + 2 [h≥3] + ceil((b(19+8w) + h(d+8w))/8).

Here d=16 for absolute indices. Even at w=4 and d=16 the data
portion costs at most 7b+6h. Hence a combined compact reply costs
at most 7+7b+6h. In the split case add the expressions for (b,0)
and (0,h), each choosing its own w. The worst bound is 12+7b+6h.
A common w can be larger than one of the split widths. Combination
need not save bytes relative to already compact split reports
on every possible input.

Round depth counts one round per outstanding batch of parallel
peer inquiries and their responses and acknowledgments. The
original two-stage protocol has depth two if it waits for notices
before requesting hidden records. A full auditor could also send
both requests concurrently, using two reports per peer in one
round. A combined inquiry uses one report per peer in one round.
Sequential early stopping has depth one plus its actual number
of requested hidden reports. These counts are logical dependencies,
without any claim about physical network time.
