# Why total exercise, total charges and bill reconstruction differ

## The 36-record contract

With the independent owner commitments, every purchased event is
caused by one complete contribution or a pair. No supplier joining
a fixed roster removes an event. Thus the union of singleton and
pair **event sets** suffices to recover the exact event set at any
mask. This relies on the assumptions in the
[fixed-schedule argument](../direct_flight_monotone/PROOF.md).
Cardinalities alone need not reveal overlap. Neither identical
event sets nor the singleton and pair charge totals guarantee
identical total charges for larger groups.

Take three nonroot sellers with one qualifying complete price
each, all on different slots. No seed, question or eligible
buyer. All other enrolled endpoints contribute nothing. In
one world the three prices arrive at barrier one. In another
they arrive at three successive barriers. Each published price
is the new minimum for its slot. A single price uses four bytes.
Two in one packet cost eight, three cost eleven. The common
support is fixed and paid. In both worlds any of the three
active alone costs 28, any two cost 56. Any inactive helper
added to these configurations makes no difference. All five
ledger fields of all 36 records therefore agree. Together, the
three separate announcements cost 84. Simultaneous announcements
cost 12 up, 24 back to the three sellers and 44 to the other four
nonroot sites, totaling 80. This ambiguity already holds without
control charges, price suppression between sellers or ties.
A second-order projection of utility omits every higher-order
effect, including this one. It is only a baseline.

## A richer offline record

Instead of charging each separate deployment by restarting its
protocol, give a trusted auditor the same paid private data as
the simulator. This includes candidates absent on the all-active
wire. A population is a set of supply masks. Bit m signals the
presence of mask m. Supplier i participates in exactly those m
having bit i set. Intersections therefore select every required
party for a quote. All masks keep the same buyer tape, receiving
connections, broker, primary support and time order.

On each barrier, first price all eligible buyer rights using the
prior joint partition of price and winner. Removing the buyer's
bit from the supplier mask preserves the exact exercise contract.
Then record independent seeds, including their same-day repeat
filter. On the matched path forward the first seed of each
nonroot owner and slot to its fixed partner if time remains,
regardless of other suppliers. The receiver remembers the row
precisely when its owner supplied. To reply, the destination
must also supply and improve both public and own complete quotes.
On all remaining masks the sender's cheaper-than-public full bid
is eligible. Producing every potential root join once then
restricting it to the masks containing both contributors recovers
all joins, since root-private pieces carry the root bit too.

For each slot sort the actual cheaper candidates in the original
tie order. Take only the part of each population not yet awarded
to an earlier candidate. Keep the old winner where no candidate
was cheaper. The new partition is disjoint. A peer gets the new
price only when it did not itself upload the same minimum. Even
ties must suppress that peer's correction. This proves the
invariant by induction. Origin, sale and correction all retain
the endpoint identity wherever relevant.

For every direction, barrier and endpoint split the population by
the presence or absence of each conditional field. Equal resulting
payloads are charged together after the original encoder and
decoder round-trip. Empty price payloads add zero incremental
cost. The primary mask still has its original transmission charge.
The same technique prices the control path using actual exercise
requests, not repeated hypothetical revenue. Values for all
supply masks are expanded after the last barrier. Worst case
all masks can yield different frames. The construction still
uses 256-bit populations. It makes no claim of polynomial scaling
with endpoint count.
