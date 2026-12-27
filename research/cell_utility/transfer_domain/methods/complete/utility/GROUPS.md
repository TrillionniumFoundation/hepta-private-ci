# How concentrated is the historical screen score?

**The total proxy for the product screen is positive across a broad set of group deletions. Its incremental gain over the linear screen is fragile.** The product screen scores +132 and the linear screen +116 on exactly the same 977 assessment dialogues. Erasing the former positive total takes at least 106 targeted deletions. Erasing the +16 paired advantage can take just four. Both screens still fail the original recall requirement.

| Fixed comparison | Active dialogues | Positive | Negative | Zero | Total score | Least deletions allowing a nonpositive score |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Simple refusal | 0 | 0 | 0 | 977 | 0 | 0 |
| Linear | 205 | 183 | 22 | 772 | 116 | 97 |
| Products | 230 | 204 | 26 | 747 | 132 | 106 |
| Products minus linear, paired | — | 67 | 39 | 871 | 16 | 4 |

The original counts alone allowed 1 to 240 positive product groups and 0 to 27 negative ones. The replay resolves these to 204 and 26. An active group contains at least one selected proposal. The paired row counts directions of change within each dialogue. Unchanged net scores do not show that two proposals were identical.

### Sensitivity to simultaneous removal of whole groups

Each cell gives the minimum and maximum remaining net score over all ways of removing exactly k of the 977 groups. The paired column uses one common omission set for both methods.

| k | Linear | Products | Products minus linear |
| ---: | ---: | ---: | ---: |
| 1 | 114 to 120 | 130 to 139 | 10 to 23 |
| 5 | 106 to 136 | 122 to 155 | −6 to 39 |
| 10 | 96 to 156 | 112 to 175 | −26 to 59 |
| 25 | 72 to 202 | 82 to 228 | −69 to 113 |
| 50 | 47 to 202 | 56 to 230 | −94 to 127 |
| 100 | −3 to 202 | 6 to 230 | −111 to 127 |

These ranges depend on the original correct-minus-four-times-wrong convention. If a common additional cost c is applied per offer, the linear total crosses zero at 116/226 and the product total at 132/267. Their difference is 16−41c. At c=16/41, the advantage disappears even if processing costs otherwise agree. Additional product-specific evaluation overhead d per assessed dialogue subtracts a further 977d. These are conditional arithmetic breakpoints. No measured human costs, causal benefits or monetary conversion support settlement.

### Precision and recall under targeted deletions

| Product screen, groups removed | Remaining precision | Remaining nonempty recall |
| ---: | ---: | ---: |
| 0 | 89.8876% | 8.0324% |
| 1 | 89.8113% to 90.5303% | 7.9730% to 8.0514% |
| 10 | 89.0688% to 93.7255% | 7.4327% to 8.2097% |
| 50 | 85.8639% to 100% | 5.7102% to 8.8509% |
| 100 | 80.8511% to 100% | 4.1478% to 9.6006% |

Even the most favorable set of 100 deletions cannot raise the product recall to 10%. At least 125 specifically chosen omissions would be needed to satisfy both original point conditions on the remaining product sample. The corresponding minimum for linear is 211. The simple rule selects nothing and has undefined precision. These are exact sensitivity minima with the model, threshold and per-dialogue predictions fixed. They do not justify exclusion, deployment, payment or a revision of the historical decision.

The [plan](GROUP_PLAN.md) was locked at fc3660521bd15eef54721678fb656d16cd131f6b after the existing screen results were known. The [runner](group_run.py) repeats the parent fit, frozen split, calibration and assessment locally. It checks the complete parent aggregate for exact equality, then computes group sensitivity. All three rules use the same assessment dialogues, including every group with no selected object. It writes only the [aggregate receipt](groups.json). No individual score, proposal, text, model, dialogue identifier or omission list is retained.

These are normalized matches to a simulated teacher with previous teacher events visible. No observation establishes that a person requested or used any suggested service, that the candidate would work as a live operation, or that its true cost or counterfactual benefit was observed. The original point and resampling decisions are preserved. Removing groups below is a mathematical stress test. No dialogue was removed from the assessment, and no new independent dialogue is claimed.

## What the marginal counts alone tell us

Let n be the number of groups and C,W the exact and incorrect selections. When C+W≤n, the number of positive groups can be as small as the indicator of C>4W and as large as C. The number of negative groups ranges from the indicator of C<4W to W. The number of zero groups lies between n−C−W and n minus the indicator of a nonzero total. Put every event together to reach the concentrated extremes. Put each event in its own group to reach the dispersed extremes. These are sharp over counts alone, without restricting how many objects a dialogue can contain. They are separate marginal statements.

## Sharp leave-group bounds

Each group contributes P offers, C exact proposals, M exact nonempty proposals and A true nonempty calls. The proxy of a group is Z=5C−4P. To minimize the remaining sum after k deletions, remove the k largest group contributions. To maximize it, remove the k smallest. For a paired comparison, subtract the two contributions within each group before sorting. Independent sorting by rule would allow incompatible deletion sets.

For a retained fraction ∑u/∑v with positive denominator, optimize the linear score ∑(u−qv) at a trial ratio q. Take the largest n−k scores for a maximum, or the smallest for a minimum. Prefer positive denominators at ties. If all chosen denominators are zero, every chosen numerator is zero as well. Replace one such item with the best positive-denominator alternative. This maximizes or minimizes the linear objective among admissible sets. If all denominators vanish, no ratio is defined. The report also flags when some deletion can make the denominator zero.

Start at the ratio over all groups. It is a denominator-weighted average of the positive-denominator subset ratios of this fixed size, since every group occurs equally often. Replace q with the chosen ratio. It improves strictly until the optimum of the linear objective is zero. Finitely many subsets guarantee termination. All comparisons use integers or exact fractions. Precision uses C/P, while recall uses M/A. Their extrema need not occur on the same subset.

For the joint point diagnostic, the recall margin is 10M−A. Removing its k smallest values maximizes the retained margin. The first k at which this becomes nonnegative is a necessary lower bound. Break equal recall margins in favor of removing smaller precision margins 5C−4P. If this witness has positive denominators and retains both nonnegative margins, the lower bound is attained. Otherwise no claim of sufficiency follows. In particular, passing the two point inequalities on an adversarial subset would not establish the original two resampling requirements.

## Reproduce privately

The [integer and ratio checks](group_bounds.py) are tested by [small exhaustive examples](test_group_bounds.py), including abstentions, zero denominators and incompatible marginal optima. Use the same pinned archive and runtime as the [original assessment](../SCREEN.md). From research/cell_utility run the following on a trusted local machine.

~~~bash
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
python3 -B -m unittest transfer_domain.methods.complete.utility.test_group_bounds
python3 -B -m transfer_domain.methods.complete.utility.group_run "$SGD_TREE" | cmp - transfer_domain/methods/complete/utility/groups.json
~~~
