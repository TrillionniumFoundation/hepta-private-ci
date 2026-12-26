# Do partial travel graphs help beyond reusing individual legs?

Keep the [paired flight simulation](../direct_flight/PLAN.md) and all
126/64 endpoint groups, dates, profiles, scoring, costs and paired
bootstrap settings fixed. This follow-up knows the training totals of
that experiment. Results on this same public schedule are exploratory.
The tools remain scripted policies. No teacher model is called.

## Permission boundary

Generate the graph from training responses only. Public calendar and
airport codebook are fixed from the earlier design. Inventory object
access is limited to the two simulator instances and the independent
evaluator. No gate can see the public inventory, a held tool result or
a flight identifier. No new training queries beyond the earlier calls
are logically needed. Charge actual replays separately. Directed edges
store only the endpoint indices, date, departure and arrival seconds,
economy and business unit prices and the three profile feasibility bits
for that leg. Reject overnight, out-of-calendar or invalid legs. Dedup
identical projected edges since only price or existence matters. Keep
no edge records in the repository. Each connection must have a valid
intermediate and meet the same layover, date and party constraints.
One retained itinerary can certify existence but its absence says
nothing about all allowed routes.

D is the union of edges returned by direct training searches. A is
its augmentation with each usable individual leg of a training
one-stop return, even if the complete connection would fail the layover
or seat test. A can contain target direct legs despite endpoint-pair
separation. E drops *all* edges whose unordered pair lies in the held
set, in both directions. Verify D is a subset of E and test E=D,
accounting for any difference. Removal uses the public training roster.
Quantify overlap by edges, unordered pairs and endpoint/date/profile
support. Never remove test cases from denominators.

## Decisions before one held tool call

1. Full graph A. Select the cheaper known valid route type, ties to
   direct. If neither is known use transfer, the frozen training-only
   intercept. Primary comparison.
2. Exactly the same rule on E with the same fallback. Report the
   algebraic consequence of not observing target direct legs.
3. Direct-support-only bitmap from A. Direct when a direct itinerary
   is known, otherwise transfer. This checks whether graph composition
   itself adds value.
4. D and E each with a second fallback. Route to transfer if a valid
   connection is known, otherwise direct. Also route to transfer on
   a known connection and use the frozen ridge on unknowns. Compare to
   the same two fallback rules on A using both kinds of known route.
5. A control rotates the complete airport-index names by one modulo 20
   without changing query codes or graph density. Include both direct
   support only and full composition on this rotated graph.
6. Earlier fixed direct, fixed transfer, intercept, ridge, shifted labels,
   expected coin and two-call union remain references.

Replay the primary route on a new simulator instance. Verify known
projected minima against an independent price bound on the corresponding
held tool return. Count strict wins and losses, finite ties, cases
where one or both minima were unobserved, cheapest successes,
feasible outcomes and internal inventory scans. Report paired intervals
for the primary minus all single-call methods and for each edge-removed
method minus fixed transfer and ridge. Success for composition requires
a positive lower endpoint against every one-call comparison including
direct support only. Success after removal requires one fixed removal
rule to have positive lower endpoints against both transfer and ridge.
No rule is selected on these outcomes. Repeat both call orders and
require byte-identical non-clock summaries.

## Eight logical contributors

Assign training groups in earlier sorted order, index modulo eight.
Cell zero is the root. Compare seven real serializations and
reconstructions of each cell's unique edge records for D, E and A
against seven direct-support bitmaps for A. In addition send each
computed routing bitmap back to seven peers and acknowledge uploads
and downloads. Use a common fixed codebook and versioned inventory
identifier. Count headers, payloads, acknowledgments and retained state
separately, including cold start and bytes per held decision. Compare
table generation, encoding, decoding and lookup CPU and wall time.
This is a local serialization ledger without network latency, consent
management, authentication or private inputs. Resolve any discrepancy
before accepting the receiver outputs. Freeze code before graph
construction and freeze the aggregate graph and decision digests before
using any held outcome for the graph study.
