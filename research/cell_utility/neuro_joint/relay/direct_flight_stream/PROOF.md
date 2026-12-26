# Causal state, evidence merge and net comparison

For one directed endpoint pair on one date, let B be the three
feasible direct profile bits. A direct search returns every available
direct leg, so applying seat and time predicates and taking a union
reveals B. Each transfer leg that individually qualifies proves a
subset P of B. Missing transfer legs do not certify absence.

Represent same-day evidence by (complete, mask). Incomplete masks
combine by bitwise union. A complete mask must contain all incomplete
bits and must equal every other complete mask for that pair. If these
checks pass, combining evidence is commutative, associative and
idempotent. If not, halt before applying the round. Keep same-day
validation evidence at the root only. Clear it each new day. The
deployed prediction for a pair equals the complete mask after any
direct search that day. Otherwise it equals yesterday's prediction
OR every positive seen today. This residual carry can produce stale
false positives. The bit is a decision rule, never an actionable
promise about current seats.

For a round with table b, each action is a function of b, a pre-agreed
endpoint key and the profile only. A batch is fixed before any search
in that round. A subsequent table is a function solely of b and the
selected responses. Induction starting from May 16 establishes that
no alternate result, future outcome, cheapest-fare flag or score can
affect the trajectory. An evaluator must recreate this trajectory
and its digest before opening its additional queries. Each actual
selected response is matched to the fresh paired simulator. Comparing
reversed reduction orders tests the composition invariant above.

The group net contrast of policy A versus B is

    wins_A − wins_B − c (all_calls_A − all_calls_B) / 64

when wins are counted inside one group and total calls refer to the
entire horizon. Serving call counts are constant per group. Shared
calls are equalized by design. At fee c, the same-day policy is
preferred to online exactly if its additional successes exceed c times
its excess calls. Both use one serving call per request. Same-day uses
252 calls on each of 12 dates and online uses 252 once. Thus if the
extra successes are S, their difference changes sign at S/2772. This
says nothing about per-scan prices or communication charges. For fixed
positive fee c, comparing the average result cannot establish that
every endpoint pair benefited.

A 128 × 3 state is 48 bytes. Each initialization or full refresh uses
14 messages of 47 header + 48 payload + 39 receipt bytes. With seven
remote peers and 48 rounds per day, a dense downlink and an uplink of
two bytes per transmitted fact cost a fixed 7 × 48 × (86 + 134) bytes
per day before any uplink facts. Count the root's own actions as
computation and zero link traffic. The last receipt is included.
