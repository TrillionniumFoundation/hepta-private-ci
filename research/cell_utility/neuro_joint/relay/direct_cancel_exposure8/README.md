# A settled update has positive incremental value only against some alternatives

In all eight charged scenarios synchronization improves over
the same local-only ring learner. For that particular comparison
its observed minimum covering service-unit rate ranges from
0.06330 to 0.16349. Against a read-free calendar the required
rate is **5.13959 to 7.96711**. At the declared rate of one,
paying for all these observations therefore fails the calendar
comparison everywhere. There was no real buyer or cash receipt.

## Information actually used

Reconstruct the committed receipts in direct_cancel_shift8.
A newly observed key is unique within a panel, including across
the eight owners. Each owner gets its immediate outcome and
every eight rounds the seven other receivers get aggregate
counts. This transports sufficient statistics, with no key lists.
A delivered count contribution is used when a later prediction
at a different receiver consults that period. This definition
does not imply any individual positive effect on loss.

| Order | Panel | Purchases | Released | Never used remotely | Used source-target pairs | Delivered pairs |
|---|---|---:|---:|---:|---:|---:|
| Fixed | Full | 5552 | 5551 | 63 | 34705 | 38857 |
| Fixed | Side 0 | 2882 | 2880 | 57 | 16611 | 20160 |
| Fixed | Side 1 | 2670 | 2667 | 53 | 16254 | 18669 |
| Reverse | Full | 5552 | 5551 | 63 | 34665 | 38857 |
| Reverse | Side 0 | 2882 | 2880 | 56 | 16606 | 20160 |
| Reverse | Side 1 | 2670 | 2667 | 55 | 16213 | 18669 |

The 22,208 observations reuse 5,552 target keys across panels
and orders. Twelve observations arrive after their last
barrier. Of 22,196 released observations, 347 are never
used remotely. Of 155,372 directed contributions available,
20,318 receive no subsequent use. These are cumulative
count contributions. They should not be subtracted directly
from the shared packet bill.

## Observed break-even rates

Conditionally credit 2 minus unhalved Brier on each settled
forecast. Same-task comparators receive their own scores in
separate comparisons. Charge 0.1 per read and 0.00001 per
application byte. Gross and costs below refer to the primary.
Local gain and Calendar gain subtract each alternative's
value at unit rate one. Required rates concern *incremental*
break-even over the corresponding alternative. A strictly
higher rate is needed for strict gain. Full covers the joint
key stream, and combined uses both separate pilots.

| Order | Scope | Gross | Costs | Local gain | Local rate | Calendar gain | Calendar rate |
|---|---|---:|---:|---:|---:|---:|---:|
| Fixed | Full | 10517.671 | 1087.899 | 5.065 | .12075 | −876.229 | 5.13959 |
| Fixed | Side 0 | 5456.154 | 820.609 | 6.004 | .06330 | −712.455 | 7.58741 |
| Fixed | Side 1 | 5058.696 | 799.358 | 2.157 | .14103 | −698.662 | 7.93832 |
| Fixed | Combined | 10514.850 | 1619.967 | 8.161 | .08518 | −1411.117 | 7.75660 |
| Reverse | Full | 10516.032 | 1087.899 | 3.559 | .16349 | −877.867 | 5.17968 |
| Reverse | Side 0 | 5456.152 | 820.609 | 5.585 | .06772 | −712.458 | 7.58756 |
| Reverse | Side 1 | 5058.332 | 799.358 | 2.169 | .14036 | −699.026 | 7.96711 |
| Reverse | Combined | 10514.484 | 1619.967 | 7.755 | .08925 | −1411.483 | 7.77022 |

At a unit payout of one the maximum covering byte price
against the local-only comparator is 0.00006116 to 0.00015798,
depending on the scenario. This charge covers the scheduled
stream as a whole. It does not establish that allocating the
value to each contributing Cell is possible without transfers.
The free calendar assumes externally supplied queries and no
requirement for paid feedback. Only the research harness uses
labels to compare it. A read-free commercial service could
require another way to verify its quality.

## What a random schedule would predict

Fix the pilot and each receiver's actual exposure times. The
three hypothetical laws use empirical period frequencies
with independent replacement (IID), without replacement
within a period (pool), or without replacement within each
receiver and period (owner). The last preserves composition.
These distributions depend on all settled outcomes. Their
expectations are post-hoc, unavailable to an online forecaster.

The first three columns show predicted net gains over the
same local-only alternative. The next three compare with
the best of six original-strength deployments selected by
expected billed loss in each law. In the actual sequence
the primary beats all six in only three of eight scenarios.

| Order | Scope | IID local | Pool local | Owner local | IID best | Pool best | Owner best |
|---|---|---:|---:|---:|---:|---:|---:|
| Fixed | Full | 5.854 | 5.755 | 4.892 | .019 | −.001 | .192 |
| Fixed | Side 0 | 8.274 | 8.125 | 6.527 | −.051 | −.055 | .287 |
| Fixed | Side 1 | 2.982 | 2.820 | 1.833 | −1.637 | −2.088 | −2.632 |
| Fixed | Combined | 11.256 | 10.945 | 8.360 | .030 | −.044 | .160 |
| Reverse | Full | 5.895 | 5.798 | 4.897 | .044 | .024 | .346 |
| Reverse | Side 0 | 8.279 | 8.132 | 6.309 | .042 | .039 | .416 |
| Reverse | Side 1 | 2.998 | 2.838 | 1.925 | −1.621 | −2.070 | −2.540 |
| Reverse | Combined | 11.277 | 10.970 | 8.235 | −.002 | −.076 | .165 |

Even the owner-conditioned result can differ in sign from
the observed sequence. For example, on reversed full the
predicted best margin is .346, with actual −.619. Only the
actual Q18 scores enter the service accounting. The laws
use the pre-rounding posterior. Each summed interval uses
outward integer arithmetic and is narrower than 1.2×10^−8.
Changing both predictions to Q18 could additionally move a
paired total by up to 0.16944 on full or combined, 0.08796
on side 0 and 0.08149 on side 1. All same-local advantages
and both direction 1 deficits against the best original
control survive this allowance. Margins near zero can be
unresolved after display rounding.

PROOF.md gives the exact crossover condition for added
observations. Under the pooled permutation, on fixed full,
5,483 individual forecast risks improve before fees, 64
tie and five worsen. A positive total is compatible with
negative early returns. No exchangeability or user growth
benefit follows from these hypothetical laws.

## Verification

Seven tests include complete enumeration of small draw laws.
Each traversal recovers the earlier decisions, clocks and
charges. The moment calculation takes 13.40–14.59 s across
three runs, separately from census reconstruction and
initial receipt replay. Observed amounts have denominator
3125 × 2^36, ratios use explicit numerator and denominator,
and interval endpoints use denominator 10^12. Tag order
is given in results.json. Positive matched and paid gains
favor the primary over the tag in question.

From research/cell_utility use TAU as in direct_cancel_read.

```sh
p=neuro_joint.relay.direct_cancel_exposure8
r=neuro_joint/relay/direct_cancel_exposure8
python3 -B -m "$p.run" | cmp - "$r/source.json"
for i in 0 1
do
    python3 -B -m "$p.run" audit "$TAU" "$i" | cmp - "$r/audit.json"
    python3 -B -m "$p.run" solve "$TAU" "$i" | cmp - "$r/results.json"
done
python3 -B -m "$p.run" timing "$TAU" 0
python3 -B -m unittest "$p.test_exposure8" "$p.test_results"
python3 -B -m "$p.report"
```
