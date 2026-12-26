# A deletion certificate with exact byte minimization

Consider a fixed date and a slot with one registered seed owner s.
For any recipient i, keep or delete its one copy, using the original
issuing time. The old root's public minimum and selected seller mask
must survive every synchronization. Preserve all other registrations,
the scheduled buyer comparisons and one-time seller grants. Assume
reliable delivery, exact deterministic processing and the original
customer-independent inventory.

## Indispensable copies

If a cooperative reply by i wins an update of the global price, its
copy is mandatory. Another recipient cannot present the same two-party
mask because the seed owner s is fixed and the other bit uniquely
identifies i. An equally priced direct combination with this same
mask would already have won the old tie by the final ordering bit.
A one-seller quote cannot preserve that mask. Another two-seller
combination selecting the same mask at the same price cannot appear
only after deleting requests. Every ordinary half submission uses
only local information, earlier submissions and the earlier public
prices, which are held fixed.

Conversely keep each copy whose recipient wins at least one such
update, and any subset of the others. Proceed in chronological order.
Each sender's new half submission and the independent primary
combinations agree with the old ones. A retained reply is unaffected
by other recipients. If a removed reply had suppressed an ordinary
complete offer, that restored offer is strictly more expensive than
the reply by the strict local rule. It cannot beat the surviving
winner or change a tie. No unselected response is needed to form a
different response. Forwarding uses a previously registered half
and one's own legs only. Thus the old best price and selected mask
survive. Future registration and eligibility therefore coincide as
well. This proves the unique minimum-copy set. It would not apply to
a price-only constraint that allows supplier substitutions.

## Where minimum bytes can differ

Sending to i changes only that remote's two link directions when the
public trajectory is fixed. This includes changing the ordinary offer
it can send, the updated public entries the root still owes it, the
temporary collaborative prefix and the exact length of its multi-entry
price code. Nothing depends on whether a different recipient had to
receive an explicit correction. All authorization and result traffic
is unchanged. Dates reset all temporary records. Therefore byte
minimization separates by date and recipient, keeping complete
co-packed messages **within** each component.

Deleting a question that never produced a reply changes no offer.
It only removes a downlink record. From one record to none this
saves six or nine bytes. From two to one the old length 19 drops
to at most nine. Above two the saving is eight. Thus unanswered
questions can be deleted even from a byte-optimal solution. Enumerate
the remaining optional questions in each recipient-date component.
When exhaustive enumeration is unavailable, the cost of retaining
only mandatory copies is a feasible upper bound. Zero, or the six
bytes per mandatory copy and four per mandatory answer, gives a
lower bound. Subtract the bounds in the reverse order when bounding
net utility.

## Small counterexample

Suppose a root registers a six-byte question that need not be sent.
A remote would provide a collaborative response of 90, then 80, then
70. Each ties a root complete bid, so the root wins by fewer parties.
On all three occasions the remote has a standalone answer exactly one
unit higher. It also sends three unrelated ordinary improvements and
needs three other, unrelated corrections from the root. All amounts
can improve at every step. Keep this one question and each update
costs 7+11 upload bytes and 11 correction bytes. Delete the question
and each costs 16 upload bytes and 16 correction bytes. Keeping the
unselected responder thus costs 6+3×29 = 93 bytes. Deleting it costs
3×32 = 96. The difference is induced by the three-to-four-record
header transition and the known-price correction rule. This numerical
counterexample is for message-level histories, without attributing
those prices to the public simulator.

The ledger uses hindsight reply sets. It is a feasible conditional
path for the old trajectories given that extra information. It does
not show that a live buyer knows the minimum subset, or that omitting
the extra questions would be legal under a different sponsor or
verification policy.
