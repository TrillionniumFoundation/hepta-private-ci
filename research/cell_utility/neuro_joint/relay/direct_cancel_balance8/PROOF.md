# What can an equalizing transfer cover?

## Three exclusive accounts

Set U = 3125 × 2^36. The simulation stores integer units of
1/U. One read costs U/10 and one byte U/100000. A confirmed
forecast of loss L earns 2−L service units. Its receipt can
settle at most one contract. The three following columns are
alternatives, each assuming a unit price per service unit.

1. Service subtracts all acquisition, installation, synchronization
   and redistribution costs from the synchronized gross credit.
2. Local compares synchronized and unsynchronized advice at
   identical local purchases and pilot. The realized difference
   in gross credit is L_local−L_sync. Equal costs cancel.
   Only synchronization and redistribution remain.
3. Calendar is given the ordered queries externally with no
   read charge or need to observe outcomes for advice. The
   realized comparison is L_calendar−L_sync less every cost
   of the synchronized deployment. The common held labels
   verify this counterfactual in the research harness.

The second and third ledgers are opportunity differences.
They cannot fund a service from the first ledger. A negative
calendar difference is compatible with positive service
credits. No service units are real revenue.

## Accounting after each confirmation

At the outset split the 5,320 pilot reads equally, charge
each owner its 46 sent ring bytes, and before every round
prepay each required new status. Once observed, credit that
round's outcomes, then charge any scheduled communication.
An ordinary application transfer sends four request bytes
and four confirmation bytes from the requester and a 38-byte
echo plus data response from the other end. Each tree edge
is traversed both ways. Thus each participant pays for
46 bytes per incident edge at a synchronization. This is a
fixed-schedule accounting convention on a healthy clock.

In each settlement prepay all control fees. An uplink sends
the signed subtree balance and a downlink sends the total
and a signed transfer. Requests, echo and confirmations cost
twelve bytes per transfer. The two passes require 7 × (20+28)
= 336 bytes, including zero instructions. Per edge the child
sends 12 on the way up and 8 on the way down. The parent
sends 8 and 20. Stakeholders are preinstalled and the host
knows the public tree, epoch, ordering and charging rules.
Control-plane provisioning and third-party billing are absent.

For balance sum S let s_i(S) = floor((S+7−i)/8) for i from
0 through 7. This convention is valid for negative totals by
Euclidean division. It is monotone in S, sums to S and places
all amounts within one integer of each other. For subtree T
the amount entering its root from the parent is

    transfer(T) = sum over i in T of s_i(S) minus the reported balance of T.

The receiver verifies this equality against the decoded total
and its own subtotal. Subtracting all children's amounts from
the received amount leaves exactly the desired correction at
each vertex. The overall sum is preserved. A negative amount
denotes the opposite direction of payment. The resulting
instructions are a net settlement, with no sequential relay loan
assumed. The trusted host posts once after all confirmations.
A simulated missing final confirmation spends all 336 bytes
and makes no posting. Reapplying a completed epoch is rejected.
This assumes a trusted atomic host. No distributed finality,
dishonest reporting or recovery protocol is analyzed here.

At most 5,552 tasks in one panel have absolute gross change
at most two each. Total read expense is at most 1,087.2.
Both message systems together cost under two units at the
prescribed rates. Equalization cannot increase the sum of
absolute balances because its shares all have the same weak
sign. Every subtree total is thus less than 12,194 U in
magnitude and a transfer is at most twice that. Both fit
in signed 64-bit fields. Stage order is common to all eight
participants. One stage with several simultaneous credits
requires atomic posting as declared.

## Reserves

Let x_i(t) denote owner i's running balance excluding its
initial reserve, immediately after every fee, receipt or net
settlement, including x_i(0)=0. The declared rule redistributes
only earned balances, leaving reserves outside the sharing
calculation. For fixed realized outcomes, the smallest
nonnegative reserve at an owner is exactly

    R_i = max_t (−x_i(t)).

Necessity follows by inspecting the lowest checkpoint.
Sufficiency holds by adding R_i at every checkpoint. A
positive eventual credit cannot pay an earlier debit.
The lower bound with unrestricted zero-cost internal movement
at identical charged stages is max_t (−sum_i x_i(t)). This
optimistic pooled amount need not support voluntary owners.
Amounts are unpriced liquidity requirements. No probability
or interest rate for such capital is assumed.

Without future outcomes the pre-agreed query schedule
allows a conservative sufficient bound. Use zero gross service
or −2 per opportunity comparison at each active owner. Keep
all actual fees and exchange times. The resulting path stays
coordinatewise below the true path between settlements. At
settlement the two total sums preserve this order, and each
s_i(S) is monotone, proving the induction across settlements.
The bound may be loose because adjacent worst cases need
not co-occur. It relies on advance knowledge of loads or
a substitute hard cap. The realized minimum cannot be promised
as an initial budget without future information.

At the end, sum_i max(0,−x_i) is outside support needed
if no further redistribution is permitted. The hypothetical
minimum with costless unrestricted final transfers is
max(0,−sum_i x_i). The latter follows by summing all balances,
then exhausting positive balances against deficits. Report
combined directions as the sum of independently financed
contracts, keeping even the floor for outside support separate.
A combined positive amount can conceal a failed side.
