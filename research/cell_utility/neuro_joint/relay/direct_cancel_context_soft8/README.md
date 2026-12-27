# Soft routing narrows the gap but fails on the two individual directions

Of nine local three-bit contexts the strongest worst-case
result uses whether any itinerary date precedes the advisory
date. With the full delivery bill its best common deterministic
choice loses 0.138271, randomized choice loses 0.079965
in expectation and averaged probabilities lose 0.064046.
Even free communication leaves a deficit of 0.053931 for
that best averaged rule. Every such continuous table thus
fails to match the individually strongest pure deployment
in all eight scenarios. These are retrospective upper bounds
on the specified classes, including ideal table discovery.

## Billed choices

Use the same four Q18 endpoints, 688 full tasks, two unseen
flight-number pilots of 206 and 119 tasks and their 325-task
union. Each is evaluated in both orders on the same archive.
The benchmark independently takes the best pure endpoint
including its own fee in each scenario. The cells install
both priors and share one synchronized stream. Full costs
9,200 bytes and the two directions cost 3,404 and 2,116
before table delivery. Per pilot a single-choice table adds
14 bytes and either soft table adds 504. Each byte is worth
0.00001 of total unhalved Brier. All table costs are charged
even when a slot is empty. The pre-agreed feature family and
research computation are excluded.

Two bits describe earlier exchange and squared-norm comparison
as in direct_cancel_context8. Initial uses current local
forecasts. Earlier uses true earlier outcomes, recent the last
four, rotated a cyclic relabeling, and none a fixed zero.
Base uses eligibility, multiple more than one distinct itinerary
key, before any date strictly before the current date and
today any date equal to it. Current statuses are unavailable
at decision time. A pre-agreed word can use these fields at
each receiver. The optimal word here depends on later outcomes.

The table shows optimized minimum total gains. The last two
columns concern averaged forecasts. Equal charges to candidate
and each pure comparator give the free values. Preinstalled
removes the 504-byte transmission per pilot while retaining
the individually priced pure alternatives.

| Third bit | Choose one | Sample | Average | Free or equal | Preinstalled |
|---|---:|---:|---:|---:|---:|
| Initial | −.179341 | −.123299 | −.111404 | −.101773 | −.106364 |
| Earlier | −.176490 | −.134557 | −.114406 | −.104751 | −.109366 |
| Recent | −.158201 | −.122138 | −.103836 | −.093623 | −.098796 |
| Rotated | −.160808 | −.104526 | −.090469 | −.080182 | −.085429 |
| None | −.228954 | −.158336 | −.143531 | −.134678 | −.138491 |
| Base | −.158706 | −.119084 | −.101226 | −.091399 | −.096186 |
| Multiple | −.178100 | −.125602 | −.112754 | −.102919 | −.107714 |
| Before | −.138271 | −.079965 | −.064046 | −.053931 | −.059006 |
| Today | −.146677 | −.096096 | −.080003 | −.070377 | −.074963 |

## Gains by scenario for the two best soft rules

Both use the before feature. The sampled table optimizes
expected gains for a fixed scenario. The averaged table
optimizes exact probabilities with the same byte width.
The final column is the reduction in loss when replacing
draws by averaging at the **sampled** table's own weights.
The first two columns use separately fitted weights.

| Order | Scenario | Sample | Average | Reduction at same weights |
|---|---|---:|---:|---:|
| Fixed | Full | −.030939 | −.064046 | .011716 |
| Fixed | Side 0 | −.017513 | .018757 | .010648 |
| Fixed | Side 1 | −.079965 | −.064046 | .003685 |
| Fixed | Combined | .170997 | .223186 | .014334 |
| Reverse | Full | .092865 | .056665 | .004638 |
| Reverse | Side 0 | −.079965 | −.064046 | .012464 |
| Reverse | Side 1 | −.079965 | −.064046 | .002672 |
| Reverse | Combined | .065683 | .097522 | .015136 |

## Omitting the direction-specific conditions

Now optimize across only full and combined in both orders.
Each row uses the same complete price schedule as above.

| Third bit | Choose one | Sample | Average |
|---|---:|---:|---:|
| Initial | .004410 | .006622 | .024906 |
| Earlier | −.004447 | −.008749 | .009961 |
| Recent | −.004447 | −.006277 | .021417 |
| Rotated | .006081 | .017415 | .022120 |
| None | −.009480 | −.018720 | −.013768 |
| Base | −.009480 | −.016164 | .013517 |
| Multiple | −.008410 | .035146 | .054572 |
| Before | .084011 | .098008 | .106851 |
| Today | .035845 | .053241 | .074235 |

With eligibility only as the third bit, the best randomization
cannot improve strictly even for free. Its free upper bound is
zero. The zero-gain hard choice is also a feasible point-mass
table at this price, closing the tiny negative lower gap.
Averaging instead yields .013517 with full delivery charges on
the aggregate requirements. This gain uses forecast convexity.
It does not transfer to both directions separately.

## Checks and reproduction

The Python verifier recomputes all contributions in integer
arithmetic. A second V8 implementation recomputed all 144 soft
certificates. The largest interval width is below 2.58×10^−8.
Every strict test is decided. Values above show feasible lower
witnesses rounded to six places. All slot, probability, pressure,
charge and scaling conventions are in PROOF.md. Seven tests
pass and both traversals agree. Three array-solver runs on the
same CPU took 5.95 to 6.47 s after audit. These times do not
include finding a table prospectively, executing a network or
acquiring real feedback.

The audit reconstructs committed choices from prior data and
performs a separate schedule pass over 688 held details to
recover the new flags. In a deployment they are already visible
in the original detail read. No additional status label is
purchased for these flags. The scenarios overlap. The result
does not evaluate learned rules outside these slot families.
Numerical proposals can vary by BLAS version. The integer checks
of stored certificates do not require repeating that search.

From research/cell_utility use TAU as in direct_cancel_read.

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
p=neuro_joint.relay.direct_cancel_context_soft8
r=neuro_joint/relay/direct_cancel_context_soft8
python3 -B -m "$p.run" | cmp - "$r/source.json"
for i in 0 1
do
    python3 -B -m "$p.run" audit "$TAU" "$i" | cmp - "$r/audit.json"
    python3 -B -m "$p.run" solve "$TAU" "$i" | cmp - "$r/results.json"
done
python3 -B -m "$p.run" timing "$TAU" 0
python3 -B -m unittest "$p.test_soft8" "$p.test_results"
python3 -B -m "$p.report"
node "$r/audit.cjs" | cmp - "$r/verification.json"
```
