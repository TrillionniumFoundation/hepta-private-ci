# Does the outcome advantage survive equal expected spending?

Keep the [two-opportunity prefix](../direct_flight_tailgame/PLAN.md),
the same two longer source profiles, monetary costs, hidden histories,
short controls and switch-law ordering. Reuse the exact chosen
outcome-blind strategy as a fixed reference. Distinguish three contracts.

* At the same per-attempt price, replay both unrestricted solutions.
* For each target and law, cap expected paid attempts by the selected
  blind strategy's count on that profile. Then impose exact equality
  separately. These are ex ante expectation constraints for each law,
  never a guarantee on a realized sample path.
* Strengthen equality to expected cumulative paid attempts at every
  deployment prefix under each law. Show analytically when this
  stronger contract forces identical expected income and regret.

In the middle two games, use a finite restricted linear program with
rational arithmetic and signed shadow prices on attempts. Match against
the full set of causal continuations by exact response generation up to
256 offers. Preserve lower and upper certificates if a gap remains.
Initialize with a feasible blind schedule mixture. Check both sides
independently, compare against small-instance exhaustive continuation
search and report all nonzero shadow prices. Verify every positive
strategy with physical income and purchase replay. Where aggregate
equality holds but timing can differ, give either a concrete counterexample
or a proof describing the remaining constraints. Distinguish synthetic
illustrations from reused archive results.

Keep communication in scope. Report bank frame, state count, additional
selector and handoff bytes under prior agreement, and the amortization
for any strictly better admissible strategy. Give no claim of empirical
training throughput or real-world savings.
