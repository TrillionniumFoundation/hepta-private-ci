# A sharp order-safe initial reserve

## Cash clock

Treat an avoided byte as one internal accounting unit, credited
only when both trusted parties agree on the associated receipt.
No external monetary conversion is claimed. A purchase of a
two-byte reply costs those bytes, eight units for the write and
one, two or three bytes for the deferred status. The shared
ledger must hold the full amount at decision time, subtract it
before the response is known, and settle the gross amount once
only at the next barrier. All other windows can be skipped. No
pending state permits a new debit. Induction gives

    balance = initial − issued costs + settled credits >= 0.

A failure never returns a gain. A success that does not expose
the amount to both sides releases no purchasing power. The
separate total saving includes every verified gross benefit
even if it has been withheld from the operational ledger.

## Receipt choices and state

For the two observed narrow shapes the packed correction price
costs three or six bytes. At most six other remote endpoints can
avoid a copy, so the gross amount lies between zero and 36.
The short implicit format encodes this amount on acceptance and
255 on rejection. The outer ordered barrier identifies the
only pending map. The old status alone only conveys acceptance
at barrier t or rejection. The explicit paths use this status
plus one or two amount bytes, including a zero on rejection.
No accepted amount may exceed six current list widths.

The enclosing channel and current pending state are necessary.
Detaching the accepted implicit receipt for amount twelve from
barrier one and placing it inside the next transaction at barrier
two yields exactly the same byte as a legitimate amount twelve.
A naked implicit byte cannot detect that substitution. There
are 132 active slots and even two distinct possible success
amounts per slot give more than 256 pairs. Full explicit time
and amount cannot both fit unambiguously into one byte over
this enlarged alphabet. Separate sequence checks on accepted
receipts catch that example, but an unsequenced negative marker
still relies on the outer context. A reset starts a new
ordered session. These checks do not prove authenticity.

## Order and status quantifiers

Fix the public phase and hence the route at each reset position.
A deployment has up to four active windows. Its local history
is cleared, while the ledger carries across resets. For each
deployment i under route r, run every binary status string at
ample funding. Write P(i,r) for the largest initial balance
minus minimum observed balance, and D(i,r) for the largest
initial balance minus final balance. The minimum includes each
prepayment before the later settlement. D is nonnegative since
a full failure path cannot credit anything. Different strings
can maximize P and D.

At a fixed order the sharp requirement is the maximum over
positions j of the sum of D values at earlier positions plus
P at j. To allow arbitrary placement order, maximize this
expression also over the distinct assignment of deployments
to positions. For each candidate i at j, remove i and process
the remaining rows in canonical order. Maintain a state for
how many slots of each of the two policy types have been filled.
A row can be unused or assigned once to either type, adding
its D to that state's value. Keep only the best value per pair
of counts. After all rows are processed the counts before j
specify exactly the required prefix. Add the corresponding P
of i. A predecessor list yields a concrete maximizing order,
completed with the remaining unused rows. No controller sees
this order or its status string during ordinary replay.

For sufficiency, before a first budget rejection the entire
history matches the ample-funding path for the same underlying
statuses. Every preceding loss is bounded by D and every interim
draw by P. The displayed maximum therefore covers the rejected
charge, a contradiction. For necessity, concatenate a realizing
D-path for each preceding deployment and a realizing P-path for
the candidate. If the bound is positive, a reserve one unit
lower must reject an action by the first largest draw, possibly
sooner. Both cases are replayed for every recorded phase.
The construction assumes all combinations of local binary status
strings are feasible. It need not be tight under correlated
constraints that rule some strings out.

## Scope

The amount is for the registered multiset of rows, relative to
the existing common broadcast service. It has no force for new
workloads, unidentified calendar members or unapproved credit.
To cover setup in the same ledger add its entire price initially.
If funding must be chosen before the phase is public, take the
maximum across phases. If a route never asks, reserve zero is
sufficient for no budget rejection, with no consumption. Aborting
a disconnected session is outside the promised service.
