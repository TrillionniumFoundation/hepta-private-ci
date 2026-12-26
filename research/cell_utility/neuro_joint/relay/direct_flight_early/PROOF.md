# Moving the grant exchange inside a window

## Stream invariant

On a fixed pair, one of two streams starts a window. The first is
the ordinary support packet. The second is a buyer request interposed
before the same packet. The old codec distinguishes them exactly.
An early buyer stops consuming input before adding its current batch
and waits. A nonbuyer sends its support packet and waits. The root
takes a first item from every stream, suspending its own cell at a
local buyer event if needed. Thus each remote is listening for a
grant or a correction at the start of settlement.

Induct over the agenda in event order. A seller can be a pending
buyer. It can answer an invitation against the last installed table
and its earlier submissions before receiving its own grant. It can
also be a buyer that already settled. Its support packet was then
drained by the root before starting any later award. An acknowledgment
is read at a dedicated point where the peer owes that exact message.
After the new decision the buyer delivers its result and receives
the acknowledgment. The root finishes seller notifications, then
drains the resumed buyer's normal upload. While that buyer computes,
it needs no further command in this window. This reestablishes the
invariant. At agenda exhaustion every proposal is present and all
buyer outcomes have been acknowledged. The root merges data only
now. Correctness assumes live ordered links, one request per buyer
date and no new observations needed for a settlement.

Waiting first for every data packet would deadlock an early buyer.
Sending a later invitation before draining that buyer's upload could
mistake packet bytes for a response. Neither shortcut is used. The
test with two simultaneous buyers as reciprocal suppliers and an
additional local root buyer reproduces both order constraints.

## Equality and timing

A buyer's request is the same prefix function as before. A positive
result sets the used flag, without changing an observation, a price
or a route. Each declaration contains the same event, slot and
mask as in the old order. The next proposal follows from the same
local facts and still uses the previous installed table. Induction
therefore preserves packet lengths, all directed updates and prices,
and local reward receipts. No new socket or idle marker is used.
The setup context identifies the protocol variant at equal length.

Record the number of local observation batches appended between
the request decision and the buyer's positive acknowledgment. Under
deferral this is 4 minus the within-window position indexed from 0,
including the current batch. Under suspension this is 0. The number
of strictly later local batches is the positive part of that count
minus one, floored at zero. The local root records its outcome at
validation as it has no loopback acknowledgment. Times use this same
definition in both modes. They exclude the subsequent seller receipt
and are not an atomic payment finality time.

There is no global zero-wait assertion. Another nonbuyer may have
completed the entire window before the first buyer receives its
decision. A suspended buyer still waits for other first items,
earlier awards, service CPU and local scheduling. Elapsed latency
can increase even when local input progress stops. Outcome changes
in a new interactive environment would invalidate the equality
claim. An omitted result aborts a measurement without a claim of
rollback or recovery.
