# Exclusive grants and the one-purchase budget

Consider one completed deployment. Each scheduled incremental check
has a unique buyer-date and date-slot in this replay. Assign the
right to at most one consenting publisher using already submitted
bids. Only after the decision does its confirmed outcome become
available. No additional payment opportunity arises when two bids
meet the threshold. A later publication cannot rewrite a grant.
Bid consent concerns the credit alone. The underlying service and
the originally paid check still run when all parties decline.

Let m be scheduled checks and g successful grants. Then 0 ≤ g ≤ m.
Let W be the extra price delivery bytes with all publishers, F
the combined audit bytes and H the control traffic including
refusals and receipts. In units of .0001 the available amount is

    B = 10000g − 1000m − W − F − H.

With a fixed advertised reward r ≥ 0 per successful grant, the least
supplement is max(0, rg−B). Necessity follows by summing the g
required payments, and paying each one exactly r proves sufficiency.
If g is positive and B is nonnegative, the largest integer reward
is floor(B/g). If B is negative even zero payment is infeasible
without a subsidy. If g is zero no price can repay sunk costs.

The stronger guarantee as in [the contract study](../direct_flight_core/PROOF.md)
assigns each coalition S only the grants it actually holds. Let
g(S) be this count and W(S) the archived re-bidding cost. The
hypothetical guarantee is

    a(S) = 9000g(S) − W(S).

A holder cannot transfer an absent member's right to itself. All
checks in the full-consent replay are successful and all scheduled
requests have a qualifying public proposal. Thus m=g and
a(N)=B+F+H. Any payment covering the full pre-audit promise must
receive at least F+H additional units, or more if some subgroups
can provide the same entitlement with less unnecessary traffic.

A useful upper check on the guarantee is to pay 9000 per right.
This covers every a(S) since W(S) ≥ 0. Only holders need receive
a payment. Indeed, for any player i without a right, a(S) may
still increase on adding i if W decreases. Consequently the claim
that nonholders never need a payment in **an optimal solution**
would need additional assumptions. We retain all eight variables
and verify the exact primal and dual bounds for each grant pattern.

For full consent there is one invitation and one outcome per
nonlocal winner. The set of allowed policies restricted to these
records must choose one element of each finite eligible set. Every
concrete realized policy therefore lies in the Cartesian product
we enumerate. Minimizing the supplement over this product bounds
what can be achieved by any such policy on this deployment, even
one with future information. This is a bound conditional on fixed
purchases and costs. It does not bound protocols that reject a
task, skip a paid check, combine control packets or negotiate
different or contingent payments.

An early tie and a late refusal are tested separately. Historical
success counts or publication counts must never depend on another
policy's realized choices or on unselected outcomes. Updating at
the end of each date prevents later checks from entering earlier
decisions on the same date.
