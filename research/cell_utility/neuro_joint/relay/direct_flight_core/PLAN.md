# Conditional reward feasibility for eight publishers

Only use prior marks in [offer](../direct_flight_offer/results.json)
and the new [complete disclosure costs](../direct_flight_short/PLAN.md).
No new purchases or labels. Keep the two rosters and the earlier
placements separate. Report each deployment, the sum over sixteen
reassignments and a contract covering all sixteen together.

The intervention grants coalition S sole publication rights.
Buyers, leg acquisition, delivery to all peers and local options
are fixed. For each of 256 subsets use the existing incremental
value in units of .0001, 10000 per hit minus 1000 per purchase
minus one per incremental price byte. Do not attribute an extra hit
for verification. Only the actual deployment's fee for one complete
audit is charged to the platform. Report absolute-index and
shared-history price encoders separately. No hypothetical audit
fee is assigned to a counterfactual start-up. This makes the
coalition promises a strong, conditional requirement.

Compare these contracts:

* Each publisher may decline credit. Require only nonnegative
  transfers to all publishers and budget balance.
* Also promise each publisher what it would earn publishing alone.
* Require all coalition guarantees simultaneously. Every nonempty
  S may demand at least its net publishing-alone value, and no
  publisher may be charged for abstaining. This also covers the
  option to mute any subset within S.

Compute the least extra budget to fund each requirement before
and after the actual audit fee. Keep gross utility, calls, delivery,
audit and subsidies as separate entries. Compare the original signed
Shapley vector, the cost of clipping its negative entries while
keeping positive entries fixed, and its worst coalition shortfall.
Check whether the extra guarantees can be funded with no subsidy.
Find the strongest sum of disjoint demands by exact dynamic programming.
Find the all-subset lower bound with fractional combinations as well.
Use rational primal and dual witnesses for every solution and verify
them independently with integer arithmetic. A floating-point solver
may propose a solution but is never trusted as a certificate.

Retain a two-substitute example, a nonintegral optimum and a
counterexample to naive zero-clipping. Distinguish disjoint sellers
from disjoint *purchases*. Two mutually exclusive sole-seller
guarantees can refer to the same buyer. Summing their outside claims
tests contract feasibility, not simultaneous realizability or the
right to sell a purchase twice. Repeated placements are sensitivity
scenarios, not independent billable tasks. No monetary valuation,
payment execution, user departure or adversarial claims.
