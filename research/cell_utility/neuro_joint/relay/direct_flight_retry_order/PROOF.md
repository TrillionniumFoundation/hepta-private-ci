# Common cap and paired accounting

A cell has one ordinary empty-response retry right on each evaluation
date. It has no right to carry unused capacity forward or use another
cell's allocation. In each simultaneous round all first actions and
responses precede the retry test. The per-cell predicate computed on
the frozen triple and actual response is ANDed with the available
right. The ledger reconstructs legality from earlier successful
issuances in the same day. Spending is independent of whether the
opposite tool subsequently succeeds. A duplicate is a violation.

The three capped policies have the same ex-ante right to 8 × 12
additional actions, including in the case of unserviceable routes.
They do not necessarily spend the same amount. An uncapped trajectory
can be reused for its capped counterpart exactly on a day where it
starts from the same public state and no cell issues twice. Likewise
a no-retry trace can be reused when it offers no eligible event.
The decisions through each preceding round then coincide by induction.
The harness checks the predicate on every actual round. No other
trajectory can donate a response to an unobserved arm.

For each full calendar record the difference to no retry of immediate
retry hits, primary hits, wire bytes, paid second calls and rounds
needing a second call. If their respective values are a, d, b, c and
r, net improvement is

    a + d − p c − w b − t r.

The previous selected path need not remain unchanged once the second
observations themselves are used as evidence. Thus d can differ from
zero. Fees never affect the committed decisions and re-pricing these
paths is exact. For a paired contrast against another capped rule,
subtract each of the corresponding components. A price threshold
alone only makes sense when the sign of the incremental quantity is
specified. The fixed initial costs cancel in every comparison. Round
penalty assumes overlap of second actions while the batch waits and
is not a measured remote service latency.

Order means use all four placements. The old order is held aside.
Deleting the booked contribution of one date from each schedule does
not reset a later state. Placement averages share a single simulator
and calendar. Successful comparisons therefore remain finite-case
sensitivity checks.
