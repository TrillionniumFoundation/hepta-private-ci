# What fits in the hold

Assume eight endpoints with a designated root, 384 slots, 12 dates,
an agreed reliable order on each link and the [existing price and
support frames](../direct_flight_carry/codec.py). Each endpoint
registers at most one local price decrease during the whole deployment.
Every remote decrease is either submitted as a bid before the next
public update or suppressed by an equal or cheaper earlier price.
Suppressed *registered* records remain available for one
[combined audit](../direct_flight_short/codec.py). A root decrease
is recorded at the root. There are at most eight registered buyer
notices, one per endpoint, local options included if the scope is
all eligible notices.

## Counting the exact worst case

Fix a slot and a publication boundary. Suppose b bids strictly
improve the previous public price, counting a root bid if present.
An empty bid set requires no bytes. If the root bids there are b−1
uploads and at most seven replies. Otherwise there are b uploads
and at most six replies, since at least one remote already knows
the winning price. Ties can eliminate more replies. In both cases
there are at most b+6 ≤ 7b price entries. Each uses at most six
incremental bytes including packing. One entry is six bytes, two
and three use 1+ceil(41n/8), four or more use 3+ceil(41n/8), which
is at most 6n for n≥4. Thus each improving bid can be charged 42.
A suppressed registration instead costs at most six bytes in the
audit, including when the absolute key requires sixteen bits.
This is covered by the same 42. A nonimproving root registration
costs nothing on the wire.

At each remote the audit has one count byte without escape, one
two-byte request and one two-byte receipt. A buyer notice adds at
most ceil((19+32)/8)=7 bytes, even with a shared width enlarged
by the hidden record. Rounding each part up separately covers
joint packing. Each remote incremental request adds 13 bytes for
buyer request, decision and acknowledgment, including a rejection.
A local buyer pays zero control bytes. With u registrations and
m remote incremental requests,

    W + F + 13m ≤ 42u + 7(5+7) + 13m ≤ 511.

The first term covers price traffic and any hidden portion of F
together. The protocol never has to communicate how many local
records were omitted. Counters start together and last twelve dates.
The scope excludes unregistered records. The rest of the grant
exchange, extra tool checks and rewards are separate, reserved
before inviting or acting. Basic support, initial configuration,
synchronization, retries and transport overhead are outside the
incremental byte model. The hold alone cannot fund a check.

Use eight disjoint single-slot improvements at boundaries 1–8,
one per endpoint. Seven remote buyers each request a distinct
slot from a different endpoint later that date with a four-byte
direct price. The wire terms are 336, 84 and 91. The sum attains
511 for both formats on this abstract tape. One more independent
root improvement at boundary 9 takes this to 553. This demonstrates
tightness for admissible protocol frames. It does not require an
actual airline schedule to realize these specific values.

## What deleting records can and cannot reveal

For each slot within a date, the public price at any boundary is
the minimum registered price so far. This follows by induction,
since a suppressed proposal cannot improve the previous minimum.
Removing registrations can turn suppressed bids into visible ones,
but cannot lower that minimum. Local consumption is unchanged.
Every retained incremental request therefore has its original paid
observation. The prior full tape additionally checks absence of
buyer-date competition and unobserved requests. Terminal extra
checks do not feed back into later publication.

With a **fixed registered notice tape**, a nonlocal request is
covered by a publisher subset exactly when that subset intersects
the set of publishers with a cheaper registered price by its batch.
This set can include redundant, previously suppressed offers. A
seller can be invited only on an actual qualifying submission. The
audit reconstructs the former set, not a second source of credit.

Reapplying a buyer's first-eligible quota after removing publishers
can change *which* notice is registered. For example a buyer may
lose day one's sole source and now register a day-two opportunity.
Thus the fixed-notice subset comparison is conditional. The five
main service variants each recompute buyer registrations from
their own public prices. The alternative excluding local notices
cannot later recover what was never registered.

The earlier [admission proof](../direct_flight_admit/PROOF.md)
for maintaining nonnegative credit uses a fixed hold and independent
request risk bounds. With a 511 hold the same induction applies to
up to eight incremental requests. The earlier count-optimality
argument is restricted to two requests and does not extend here.
