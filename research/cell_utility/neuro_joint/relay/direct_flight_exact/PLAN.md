# Exact selective disclosure after the interval test

The [relaxed certificate](../direct_flight_bound/PLAN.md) left a
one-success gap in 13 of 34 cases. Every end-of-day interval was a
singleton. Resolve those gaps on the same old and exchanged routes,
the original order and 16 order perturbations. All results remain
post-hoc with paired labels. This is an optimum for the disclosure
family with unpriced communication, not a deployment recommendation.

## Exact class and state

For each scheduled request a reader may consult the opening table plus
any subset of earlier complete response records from the current day.
A decision may ignore a record used in another query, including one
previously used by that endpoint. Same-round interactions are forbidden.
A complete full merge remains mandatory after the final round of the
day. The minimum-price unit reward, fixed decision rule, simulator and
all task inputs are unchanged. This permissive per-query read model
admits one request at a time at each endpoint. A persistent cell
retaining all earlier disclosures or its own observations may be
strictly more constrained.

Use a round dynamic program over the slots that have not yet been
requested, differ from opening, and are covered by an earlier chosen
response. For each reachable state enumerate every simultaneous choice
to see or withhold available changes, then merge identical future
states. Recheck the previous scalar and bit interval certificates before
each date. If the boundary is not forced, stop the day-separable
computation. Cap at 65,536 distinct states per round and 1,000,000
transitions per day. If exceeded, retain the previous witness and
upper interval and disclose the unresolved gap for that case.

For equal primary reward minimize the number of decisions ignoring a
change that is already available on the chosen path. Use lexicographic
direct-before-transfer for canonical ties. Count all reward-optimal
action paths and the subset with this minimum. Reconstruct a concrete
set of earlier observations for each canonical decision and check the
complete daily merge. Recompute selected search results, fees of the
evaluator, and work counts. Repeat in reversed reduction order. Check
with exhaustive tiny histories, including a case where waiting helps.

## Additional restrictions and interpretation

Test whether the canonical optimum also admits persistent disclosure
of whole response records to individual cells for the identity and
16 prior cell assignments, with and without mandatory immediate local
evidence. Test a stricter persistent global broadcast before each round.
A failed realization applies to that canonical path only. Check
persistent feasibility by avoiding any record that would force a
future decision to abandon a required opening value. Independently
replay each successful construction. Show one-round witness gaps,
timing of forced misses and what information would be needed to
surpass the certificate. Do not export raw queries, legs or fares.
