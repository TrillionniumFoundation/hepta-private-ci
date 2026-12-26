# Ordered local stream and charges

A session has seven independent full-duplex links. The ordinary setup
and close exchanges cost 440 bytes per link including receipts. The
initial aggregate uses eight deterministic disjoint shards of the
previously learned 384-bit support table. This reuses the old table,
without recreating the original distribution of training rows. Each
side acts on a private, prerecorded schedule of selected observations.
All processes are trusted and share the same machine. Fork is used
for timing and stream transport, with no isolation claim.

## A control namespace without another byte

At a support boundary, the existing support frame starts below
233. If there is an optional price prefix it starts between 233
and 237 inclusive. The remaining 18 leading octets have exactly
18×256=4608 two-byte words. Use them for event numbers 8j+i,
where j ranges from 0 to 575 and i is the buyer endpoint. This
keeps all identifiers. The two-byte end receipt is expected only
after both sides have handled the final data frame. Even the last
event, which can use the same pair of octets, is interpreted in a
different state.

A peer sends an optional buyer request followed by its support
frame before it waits for any decision. The root processes all
requests in batch and buyer order, using only prior proposals.
An offer sent in the enclosing support frame first becomes usable
in the next four-batch interval. Requests arriving during the
interval are held until its last batch. The final tool observations
are terminal, so this changes wall-clock availability and does
not change subsequent actions in this fixed-tape experiment.

On a downlink, an event addressed to its buyer is the outstanding
buyer decision. An event for a different buyer is a seller invitation
unless the receiver has already committed to this event, in which
case it is the result. The endpoint checks its original eligible
bid, currency of the date and causal publication before accepting.
The root needs the seller's receipt before concluding that outcome.
A refused or unavailable quote may be passed over. A different
price is not accepted as the cited quote. New lower bids can be
published where the registration rule permits. An accepted offer
has no reassignment after a failed settlement. Incomplete service
leaves sunk costs and no completed deployment receipt. There is no
retry protocol or recovery guarantee.

The buyer exchange is 8+3+2 bytes and the seller exchange is
8+3+2 bytes. An outcome costs 3+2 bytes on each affected remote
link. A remote denial costs the entire buyer exchange. No dummy
message denotes silence. The ordinary support reply ends the
command list for that round. One combined audit per remote
includes a two-byte request, one self-delimiting payload and a
two-byte receipt. The request, reply and receipt counts are
checked against actual stream writes. Data acknowledgments
are implicit in the next message in the opposite direction
with matching support sequence, ending with the dedicated final
receipt. Closing and audit are outside the data sequence.

The free arm keeps the preceding conditional 512 hold and verifies
applicability after replay. The two constrained arms use 511.
Admission uses the prior worst-case visible-offer calculation.
Within each batch all admission choices occur before the results.
A denial cannot consult the extra result. A granted check consumes
its cost even if all sellers subsequently decline. Amounts are
simulated in .0001 units. The paid history is never supplied to
the root as free control or as a data-dependent session identifier.

For m extra application sends and h hypothetical added bytes per
send, incremental net falls by mh in the equal-cost convention.
This is a sensitivity calculation on the recorded outcomes. It
does not resize the hold to accommodate new transport layers.
One application send is one call to sendall. No count of network
packets or processor instructions follows from it.
