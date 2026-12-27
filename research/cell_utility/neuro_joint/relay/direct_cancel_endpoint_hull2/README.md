# A fixed mixture cannot match the best individual deployment in every group

The four paid endpoints have different strengths. Their common
mixture cannot beat the best separately installed endpoint in
every subgroup even with free communication. Relative to the
two local-update endpoints alone, a positive advantage is possible
at zero price but disappears well before 0.00001 per byte.

## Witnesses

Use the previously committed advisory forecasts and labels.
The order within each Cell is fixed or reversed. The disaggregated
test requires simultaneous strict improvement on the full set,
combined unseen and each unseen direction, in both orders. The
aggregate test omits the individual directions. Scenarios overlap.
No new labels or independent replications were introduced.

Endpoint 0 uses the ring pilot and local updates, 1 uses the
dense pilot and local updates. Endpoints 2 and 3 respectively
add the same external increments every eight rounds. A candidate
installs only the priors required by its allowed support. A pair
of synchronized endpoints requires one stream of increments.
The pure comparator is the cheapest loss-plus-communication
choice separately in each scenario. It is an offline benchmark.

The value is the largest possible worst-case **total** net Brier
gain under one common mixture. Positive means strict dominance.
The displayed values round certified intervals. The last column
is the mass placed on endpoint 2 in the lower witness. The
remaining mass is on 3.

| Required cases | Pure set | Byte price | Worst net gain | Weight on 2 |
|---|---|---:|---:|---:|
| Disaggregated | All four | 0 | −0.166013597 | 0.703188441 |
| Disaggregated | All four | .00001 | −0.168768729 | 0.706050890 |
| Disaggregated | 0 and 1 | 0 | 0.004732014 | 0.033201923 |
| Disaggregated | 0 and 1 | .00001 | −0.019730158 | 0.122934575 |
| Aggregate | All four | 0 | 0 | 1 |
| Aggregate | All four | .00001 | 0 | 1 |
| Aggregate | 0 and 1 | 0 | 0.404984409 | 1 |
| Aggregate | 0 and 1 | .00001 | 0.321264409 | 1 |

The classifier uses a joint install of 828 bytes per panel
when both priors are needed. Standalone ring and dense pilots
use 368 and 644. Add 8,372 bytes on full or 2,576 and 1,288
in the two separate directions for ongoing updates. Charging
only the ring pilot for endpoint 2 saves 460 per panel versus
the previous offer protocol. That explains its larger aggregate
margin against 0 and 1 in this study. Pilot reads and paid local
statuses are identical by construction, so their costs cancel.
There are no processor or physical transport charges here.

The integer verifier covers 120 support-specific programs. Every
global interval is narrower than 1.3×10⁻¹². The two aggregate
four-endpoint intervals initially span [0,10⁻¹⁵]. The separate
integer check in price.cjs closes both ties exactly. Endpoint 2
is best among pure endpoints in all four aggregate scenarios.
In fixed full its loss advantage has directional slope at most
−0.34368185 toward every other endpoint. Any mixture retaining
2 pays at least as much and cannot improve. Omitting 2 could
save at most 8,372 bytes, worth 0.08372 at the higher price.
Concavity then rules out strict improvement in either case.

## Exploratory continuous price boundary

This additional check reuses the same published Gram entries
after the two-price study. With both directions required and
local updates 0 and 1 as comparators, the critical nonnegative
price is enclosed by

    0.000002044279430669160 ≤ critical ≤ 0.000002044279430670982.

Below the lower endpoint a single fixed mixture beats both local
controls in all eight scenarios. At or above the upper endpoint
strict dominance is impossible. The interval width is
1.822×10⁻¹⁸. An initial diagnostic aiming for 10⁻¹⁹ width failed.
The verifier retains the full enclosure. This is a post-hoc
threshold in Brier units per application byte.

First, with no synchronization, the reverse direction 1 loss
is minimized by dense among the two local endpoints. A mixture
using both pays extra. Pure ring cannot improve strictly over
itself. With synchronization and only a ring pilot, the tangent
at 3 in reverse direction 1 bounds the gain versus 1 by at most
−0.07956799 before charges. The synchronized ring costs more
than 1. With only a dense pilot the tangent at 3 in fixed full
bounds gain versus 0 by at most −0.02096527 before charges.
Only the joint pilot and common increments remain.

Every remaining support pays the same bill. For comparator j
in scenario s let Δ be the positive byte difference. The largest
permissible price for mixture x is the minimum over 16 pairs of

    (G_s[j,j] − xᵀG_s x) / Δ.

For the lower witness use 0.050649175054892 on 2 and the
remainder on 3. For the upper witness take the tangent to each
ratio there. Give weight 0.443897736555174 to fixed full versus
0 and the remainder to reverse direction 1 versus 1. Maximize
that weighted tangent over all four vertices. With H equal
to the stored floor of 10^15 G, the lower numerator uses
H[j,j]−1−xᵀH x. For upper tangent vertex i use
H[j,j]+2+xᵀH x−2(Hx)_i. These enclosures use nonnegative
weights summing to one. The script rounds outward through both
divisions. All entries and witnesses use BigInt. No endpoint
is trained or chosen on future outcomes.

## Verification

The replay recovers the earlier forecast commitment, all pure
and paired midpoint scores and the wire ledger before evaluating
supports. Seven Python tests pass. Both traversals and all three
solve replays agree on the recorded host. Three solves took
2.84–2.98 s locally, including numerical search and verification,
excluding reconstruction of the archived predictions. Floating
search on another host may produce different witnesses. Integer
verification of the supplied witnesses does not depend on a
solver. price.cjs and price.json were checked using a V8
JavaScript engine with the same raw audit bytes. The command
below supplies the equivalent Node.js entry point.

Use direct_cancel_read's TAU from research/cell_utility.

```sh
p=neuro_joint.relay.direct_cancel_endpoint_hull2
r=neuro_joint/relay/direct_cancel_endpoint_hull2
python3 -B -m "$p.run" | cmp - "$r/source.json"
for i in 0 1
do
    python3 -B -m "$p.run" audit "$TAU" "$i" | cmp - "$r/audit.json"
done
python3 -B -m unittest "$p.test_results"
python3 -B -m unittest "$p.test_hull2"
python3 -B -m "$p.run" solve "$TAU" 0 | cmp - "$r/results.json"
node "$r/price.cjs" | cmp - "$r/price.json"
python3 -B -m "$p.report"
```
