# How much group drift would erase the observed advantage?

The [signed correction](../REPAIR.md) gains 44 proxy points over the [product screen](../SCREEN.md) on the same 977 dialogues. If **every** dialogue stays within ±10% of its original weight, the paired gain is between 17 and 71. If **1% of total mass can concentrate** on a single dialogue after a uniform reduction, the gain can instead be as low as −34.6. These are different descriptions of a population change.

No new dialogue entered this replay. The historical signed gate still fails its lower recall bound (9.57%) and its paired interval against the screen still spans −11 to 98. These fixed-sample calculations do not rerun the decision under a new acceptance rule. No service was used or executed, no person was identified and no benefit, realized cost or reward is inferred.

## Common assessment

The [plan](DRIFT_PLAN.md) was locked at a1f9be2b3c3b978acd981548a975194ff151b99a before this comparison. The [replay](drift_replay.py) computed one extraction, then repeated the frozen calibration and assessment for all ten original rules. It required exact equality of all non-timing rule summaries with [screen](../screen.json), [expansion](../expand.json) and [correction](../repair.json), including the previous resampling results. It also matched the repeated product baseline within every group. The correction receipt has SHA256 94c5653e0149f8570be35aee0bf15413a8f45d017752abafaa98d8d3eb04bafe. The [new receipt](drift.json) holds only aggregate results, source fingerprints and checks. No dialogue identifier, weight vector, model, per-dialogue score or proposal is saved.

The score is correct proposals minus four times incorrect ones. A withheld proposal contributes zero. Precision uses all selected proposals. Nonempty recall counts exact nonempty matches over the 2,963 nonempty reference calls. The point requirements are precision ≥80% and nonempty recall ≥10%. Empty coverage gives undefined precision. A ratio with a possible zero denominator cannot satisfy a universal threshold.

| Rule | Active groups | Positive / negative / zero | Worst score × count | Best score × count | Total | Precision | Recall |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Screen, products | 230 | 204 / 26 / 747 | −7 × 1 | 2 × 26 | 132 | 89.89% | 8.03% |
| Expansion, products | 312 | 259 / 53 / 665 | −7 × 1 | 2 × 29 | 87 | 84.87% | 10.12% |
| Repair, signed | 307 | 273 / 34 / 670 | −8 × 1 | 3 × 2 | 176 | 89.89% | 10.63% |
| Repair, preserve control | 329 | 279 / 50 / 648 | −8 × 1 | 3 × 3 | 128 | 86.60% | 11.14% |

An active group has at least one proposal. The preserve control keeps every original screen acceptance. It meets its separate historical quality bounds, but its paired change is −4 with interval −50 to 39. It stays a control. The signed rule and the product screen have exactly equal unweighted precision, 80/89, despite different absolute error counts.

## Sharp radii

Let n=977. Each group starts with weight 1 and the weights sum to n. For a radius r between zero and one, bounded shifts require each weight in [1−r,1+r]. Concentrated shifts require only the lower bound 1−r, allowing the free mass nr to follow any distribution on these same groups. There is no assumption of independent groups. Neither set covers events outside this archive.

| Rule | Strictly positive total, bounded | Both point requirements, bounded | Strictly positive total, concentrated | Both point requirements, concentrated |
| --- | ---: | ---: | ---: | ---: |
| Screen, products | r < 33/82 | none | r < 132/6971 | none |
| Expansion, products | r < 29/163 | r ≤ 37/3339 | r < 87/6926 | r ≤ 37/6876 |
| Repair, signed | r < 44/111 | r ≤ 187/3433 | r < 22/999 | r ≤ 22/999 |
| Repair, preserve control | r < 32/127 | r ≤ 337/3557 | r < 16/993 | r ≤ 16/993 |

Under bounded shifts the signed rule's recall first binds at r≈5.45%, while the preserve control remains above both point thresholds until about 9.47%. Concentration changes the ordering. The signed rule tolerates about 2.20% compared with 1.61% for preserve. Here precision binds first for both. At exactly 80% precision with a positive denominator, the total score is zero.

| Lower bound at r=5% | Bounded total | Bounded precision | Bounded recall | Concentrated total | Concentrated precision | Concentrated recall |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Screen, products | 115.6 | 88.98% | 7.57% | −216.55 | 69.18% | 7.16% |
| Expansion, products | 62.55 | 83.62% | 9.56% | −259.3 | 69.32% | 9.03% |
| Repair, signed | 153.8 | 88.97% | 10.05% | −223.6 | 69.74% | 9.48% |
| Repair, preserve control | 102.6 | 85.46% | 10.53% | −269.2 | 68.45% | 9.93% |

Each column is optimized separately. The same weights need not attain every lower bound. Both requirements hold universally exactly when each holds universally.

## Paired changes use one common set of weights

| New minus old | Positive / negative / zero | Least / greatest | Score change | Strict sign preserved, bounded | Strict sign preserved, concentrated |
| --- | ---: | ---: | ---: | ---: | ---: |
| Signed minus screen | 104 / 36 / 837 | −8 / 5 | +44 | r < 22/135 | r < 11/1965 |
| Expansion minus screen | 69 / 33 / 875 | −5 / 4 | −45 | r < 45/191 | r < 45/3953 |
| Signed minus expansion | 76 / 41 / 860 | −5 / 5 | +89 | r < 89/263 | r < 89/4974 |

Subtract the two rule scores within each group before optimizing. For signed minus screen, the exact worst bounded gain is 44−270r. With concentration it is 44−7860r. The latter reaches zero at about 0.560% of mass. Expansion helps more groups than it harms yet loses score because the improvements and losses differ in size. Zero score change does not imply identical suggestions.

For signed group values z with sum S, sorting and moving r units from the upper half to the lower half gives the minimum bounded sum. Equivalently subtract r times the sum of absolute deviations from the median, leaving a middle observation unchanged for odd n. The reverse move maximizes the sum. In the concentrated case the minimum is (1−r)S + nr min(z) and the maximum uses max(z). Linear objectives attain these extrema at vertices. Each result therefore has a finite witness.

For a candidate lower ratio q, minimize the weighted sum of numerator minus q times denominator. A zero optimum certifies a sharp lower bound only when a minimizing weight assignment can have positive denominator. The [independent check](drift_bounds.py) orders tied bounded residuals by decreasing denominator so the largest denominator receives the most weight. It verifies both the residual sum and the denominator exactly. It also checks the median formula. The upper bound reverses the residual sign. Under concentration it evaluates every vertex with positive denominator separately. The universal point tests additionally exclude any zero denominator. The [tests](test_drift.py) enumerate tiny examples and check every reported radius against the original totals and interval nesting.

## Reproduce on a trusted private machine

Use the same archive and environment as [the correction study](../REPAIR.md). Set DRIFT_ENGINE to the absolute path of qualification/trajectory-useful-learning/public_drift.py from Trillionnium-Chain at 40399cac94557aa6206df8eff13a68746457479c. The [runner](drift_run.py) requires its pinned SHA256. The computation runs locally. No data is sent to the other repository. From research/cell_utility run

~~~bash
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
python3 -B -m unittest transfer_domain.methods.complete.utility.test_drift
python3 -B -m transfer_domain.methods.complete.utility.drift_run "$SGD_TREE" "$DRIFT_ENGINE" "$LOCAL_TIMES" | cmp - transfer_domain/methods/complete/utility/drift.json
~~~

The [local measurement](drift_times.json) recorded 240.53 process CPU seconds and 255.23 wall seconds for extraction, fitting and rechecking the original summaries. All ten rule envelopes, three paired comparisons and independent endpoint checks together took 3.016 process CPU seconds and 3.016 wall seconds. Timing excludes imports, final serialization and CPU in any child processes. These figures describe this replay only.
