# Packing one conditional half exactly

The evidence offer is a six-tuple (slot, side, intermediate airport,
time, party price, direct high). The directed route follows from the
384-slot roster. Excluding both ends of that route leaves 18 choices
for the intermediate. Rank them in public airport order. For an incoming
leg the arrival second lies between 1 and 83698 inclusive. Its
whole-minute grid is 1 through 1394. For an outgoing leg, departure
seconds range from 2701 through 86398, so use whole minutes 46 through
1439. Both yield exactly 1394 possible times. A non-minute input stays
on the general path.

For the short path both totals must be exact multiples of the party
size. With x the per-person partial price and y the high, 0 ≤ x < y < B,
the integer y(y−1)/2 + x ranges over 0 through choose(B,2)−1 exactly.
Its inverse takes y = floor((1+sqrt(1+8r))/2) using integer square root.
There is no price floor other than zero. Profile determines whether
the stored numbers must be multiplied by four or by one on recovery.

The first byte of a short record must lie between 239 and 254.
Therefore a fixed six-byte code has exactly 16×256^5 = 17592186044416
words. The required count is 384 × 2 × 18 × 1394 × choose(B,2).
At B=1351 the count is 17573392972800. At B=1352 the count exceeds
capacity. Distinguishing these records is necessary for exact
reconstruction. Mixed-radix ranking with the above ranges suffices,
leaving unmatched words that the receiver must reject. This is a
sharp bound for the chosen namespace and full rectangular slot,
intermediate, minute and triangular price domain. Private shared
dictionaries or fewer permitted tuples could change it.

First byte 238 introduces a general eight-byte record, including
nonminute times, high fares and nonmultiple party totals. A one-record
tag applies only when there is no collaborative reply in the same
direction. All other cases use the previous direction-specific
grammar, including marker 237 with its high extension bit. A tagged
record can be followed immediately by standard price updates or by
the mandatory support. Reject a second prefix before the next support,
an impossible transfer station, a missing suffix and any stale date
ordinal. Preserve the original grants and exposure. No information
about future assignments is needed.

For a fixed trajectory let A be the extra success count over complete
publication and D the extra bytes remaining after deleting **all**
partial record, header and collaborative answer prefixes. Under the
same complete-price messages, control exchanges and costs, a strict
improvement requires the retained partial traffic to be below
1000A−D. This numeric ceiling may be unattainable. The argument does
not bound protocols that change who observes which offers.
