# A shared worst-case debit known from ordinary updates

Each session begins with B=336 price bytes, the price portion of
the [511-byte limit](../direct_flight_511/PROOF.md). Write c=6 for
32-bit published prices below the original sentinel and c=4 for
unsigned 16-bit prices in [0,65535]. Eligibility still requires
a strict improvement, never an equal quote. The buyer price
and the high bits of a large direct amount remain unchanged.

## Why simultaneous bids cannot spend a credit twice

The eight endpoints begin a boundary with the **previous** agreed
price table, B, chronological boundary t and agreed phase offset.
They can compute a=min(8,floor(B/(7c))) and the same a distinct
authorized senders. Each has permission to submit at most one
improving slot and has an exclusive risk allowance of 7c for this
boundary. All a allowances fit before any current bids arrive.
There is no second auction between the proposals and the update.
The entire first set could produce distinct improvements, which
would cost up to 7ac. One cannot rely on a future collision. In particular, seven
units suffice for one bid, and two distinct singleton submissions
at two remotes can require fourteen units. For larger simultaneous
sets the bound can be conservative because packing can save bytes.

After all proposals, let s be the number of strictly improved slots.
For s=0 no authorized sender submitted, so debit zero. Otherwise
the number of bids b satisfies s≤b≤a. Each slot carries at most
its submitted count plus six price entries across the star. If
the root bid, that price needs no upload. If the root did not bid,
at least one remote has the winning amount and needs no reply.
Therefore actual price traffic is at most c(6s+b)≤c(6s+a). This
last amount is at most 7ac, the earlier reservation. Debit exactly
c(6s+a), releasing the unspent part of that reservation only at
the next decision. The excess over actual bytes is permanently
unavailable in this protocol. The clients need no knowledge of b
or of other losing prices.

A receiver reconstructs the full public table from its own
submission, prior public prices and the received corrections.
A winning sender must include its own improvement when counting
s. Since all eight new tables are equal, all eight compute the
same debit and next B. Induction requires complete ordered updates.
Dates reset the price table and pending local offers, and never
reset B. There is no tolerance for a lost or duplicate boundary.
A failed or stale exchange stops the protocol before another
authorization. Recovering after a partition would require a
separate reconciliation layer.

## Minimum progress and exhaustion

If B<7c, a=0 and this service cannot publish a further price.
If B≥7c and an authorized endpoint has a strictly better in-range
local price, at least one slot improves. A peer with useful
information can still be inactive, the price may expire before
its turn, and a later buyer may not exist. The unconditional
lower bound on useful sales is zero.

Measured in units c, r starts at 56 or 84. An improving boundary
can transition to r−6s−a for any 1≤s≤a. At r<7 the only further
progress count is zero. Otherwise the possible numbers of additional
slot improvements **until exhaustion** are obtained by adding s
to every count for the corresponding successor. Empty boundaries
do not change this set. Enumerating this decreasing recurrence
gives 5 to 8 improvements at full width, and 7 to 12 at 16 bits.
Examples of the minimum are sequences of s values (1,1,1,2) and
(1,1,1,1,1,2). Sequences (8) and (8,4) reach the maxima. Every
sequence is attainable on abstract tapes with distinct fresh slots
from authorized publishers. Actual bytes can be lower, even when
the counter is exhausted. Keeping one active endpoint without ever
receiving a bid elsewhere can leave money unused at expiry.

## Width, audit and work

The three cases for a block of n prices are a six- or four-byte
singleton, one byte plus ceil(n(9+w)/8) for n=2 or 3, and three
bytes plus that bit-packed body for n≥4. Here w=32 or 16.
These lengths are at most cn. With 16-bit prices, for example,
the largest overhead case n=4 takes exactly 16 bytes.
The same support tags precede and follow both price formats under
an agreed session configuration. No supporting rank or slot
identifier is truncated.

No suppressed registration is made. All qualifying proposals at
one boundary, including losers, are available at the root. Seven
remote combined disclosures cost at most 7×12, and seven buyer
exchanges at most 7×13. Thus the shared counter still protects
336+84+91=511 bytes. The seller invitation, results, tool, reward,
ordinary support and transport overhead retain their individual
charges. Coverage has changed. A publisher excluded by the current
quota may become eligible later. A seller invitation must refer to
an earlier actual bid. This scheme does not preserve unregistered
replacement prices if a prior publisher disappears.
