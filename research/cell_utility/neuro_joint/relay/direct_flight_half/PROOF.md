# A bound for one exact forward quote

Consider a single new registered half at one synchronization. The
root must be able to use it in a query for its **declared slot**
against any complementary leg, accepting a strict improvement on
the sender's observed high and reporting the precise resulting fare.
There is no shared dictionary of likely flights, prescheduled slot,
earlier public price or concurrent hint. We use an empty earlier table,
an unfiltered root complement, exact integer seconds and the single
economy profile with one passenger.

There are 128 choices of directed route, two sides and 18 transfer
airports. An incoming leg can arrive at second 1 through 83698 because
a second leg must still be able to depart at or after arrival plus
2700 and arrive before 86400. A second leg can depart at second 2701
through 86398. Both intervals have 83698 values. For an unsigned
16-bit high d, the party price p can be any integer with 0 ≤ p < d.
The product of choices is

    128 × 2 × 18 × 83698 × 65535 × 65536 / 2 = 828229680019537920.

These records are pairwise distinguishable. Test only one named slot,
side and transfer airport with an opposite leg of zero price. For
different times, put that opposite leg at equality with the easier
time so the more restrictive one cannot connect. For different p,
the returned numerical price distinguishes them. For equal p and
differing highs, choose complementary price min(d1,d2)−p. This
gives equality at the smaller high and a strict improvement at the
larger. The opposite leg can have unit duration in every test.
The input domain permits zero prices and arbitrary integral seconds.

The fixed-width worst case needs at least 60 bits. Even all byte
strings of lengths zero through seven cannot represent that many
distinguishable records. The implementation uses eight payload bytes
per record and a three-byte count marker per nonempty batch. Slot
takes nine bits, side one, airport five, time seventeen, price and
high sixteen each. The marker uses an extended count with the top bit
set, disjoint from the previous maximum count of 384 complete quotes.
A batch contains 1 through 32767 half records. Empty batches preserve
the old stream. These bounds concern a lossless one-way slot-specific
interface. They do not constrain average coding in this finite
inventory, answers to known queries, interactive protocols, implicit
metadata or reusing a single leg across multiple slots.

## Why observations can be relaxed

Every candidate in the actual protocol has at least one contributing
sender with a recorded same-day direct price strictly greater than
the combined quote. This also covers the original complete gate.
The sender knows both legs in that case. Relaxing the requirement on
the complementary leg to any earlier record, including the buyer's
private observations, cannot decrease the available set. Allowing
any endpoint to hold the high, or requiring only a provider's own
leg to be cheaper than its own high, each separately weakens the
first condition. Neither of the latter two predicates implies the
other. No event should be credited twice if multiple witnesses pass.

At a given sender and slot, all eligible local halves share the
same current high. A cheaper earlier incoming leg can always
replace a more expensive later one. The inequality reverses for
departure times on the other side. Keeping an old submitted
record after it is dominated is safe within a day of static inventory.
When a new high makes it more useful, send the new high as part of
the revised tuple. The record selection can use the sender's state,
its archive and public fares only. It cannot see future direct events,
future complementary legs or the root's other inputs. Clearing all
archives at date transitions is necessary even for identical routes.

## Incremental cost

With N nonroot half records in F nonempty batches the actual unicast
prefix charge is 8N+3F. A strict saving over a baseline with at most
B units spent and H extra sales requires 8N+3F < 1000H+B, even
if all new complete-price messages, invitations and receipts were
free. This optimistic test uses H as the signed difference in sale
counts and B as the entire baseline communication charge. It is
specific to this layout. Seven prearranged links, application
authentication and a public synchronization clock are assumed.
Only the local seller eligibility observations are simulated here.
No proof of externally supplied work or settlement follows.
