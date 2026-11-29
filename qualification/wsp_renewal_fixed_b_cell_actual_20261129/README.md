# Fixed-B Q147 policy-cell study: actual five-parent result

The single frozen study completed all five original parents. Two serialized Q147 edits attain the exact fixed-B initial-value upper bound on all 32 supplied GEN graphs per parent. Three exact necessary-system certificates exclude the frozen support cell within the original parameter ball; only one of these also excludes jointly attaining all graph upper bounds.

This is a result about the original finite GEN graph families and their own-law rewards, costs and transitions. It does not establish generalization, live-market profit, all-state optimality, or production adoption.

## Fixed method and inputs

The executed source is [d5ac23486](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/d5ac23486df84994db2f779a95e54da0455dc0fe/qualification/wsp_renewal_fixed_b_cell_20261129); the frozen protocol SHA256 is `d423947a61910cc7b73547c30a89b0db35ff179e9448e612b6c2c92ba092496b`. The five parents are fit 11, 23, 37, 53 and 71. The common edit is the shared 3-by-49 Q readout. The 49 Belief coordinates and all other model content are protected.

The original ball is `4 ||delta_Q||_2^2 <= ||Q_parent||_2^2`, evaluated against the final serialized binary64 head with exact dyadic arithmetic. It is not a newly enlarged radius. Each parent shares one Q147 head across its 32 graphs.

Before any optimizer, the job verified all 178 input members, replayed all 160 original six-score arrays bit for bit, and recomputed all 160 fixed-B Bellman upper policies with exact arithmetic and the frozen tie order. The target policies did not change. The graph probabilities remain the original stored nonnegative weights; no normalization was introduced to manufacture a stochastic-law theorem.

Each parent used exactly one inner numerical active-set solve. Its nonnegative multipliers were also checked against the separate, outward-rounded necessary system. No second outer solve was needed. The neural graph was never differentiated. These are five numerical optimization calls, not zero optimization.

## Results

| Fit | Outcome | Mean original-GEN utility gain | Worst world gain | Exact certificate scope |
| --- | --- | ---: | ---: | --- |
| 11 | Candidate attains upper bound on 32/32 graphs | 0.11274488849717618 | 0 | Fixed-B initial-value optimum within the original shared Q147 ball |
| 23 | Candidate attains upper bound on 32/32 graphs | 0.09255528684671407 | 0 | Fixed-B initial-value optimum within the original shared Q147 ball |
| 37 | Frozen support cell excluded; no candidate | Not evaluated | Not evaluated | That cell only; other optimal ties remain possible |
| 53 | Joint graph upper bound unattainable; no candidate | Not evaluated | Not evaluated | All relevant optimal support choices are unique |
| 71 | Frozen support cell excluded; no candidate | Not evaluated | Not evaluated | That cell only; other optimal ties remain possible |

The fit-11 displacement norm is approximately 0.4460668601362921 against radius 0.61952322400092. Fit 23 is 0.402091280989688 against 0.5943902357165765. Both pass the exact represented-head radius, fixed-support action replay, exact graph-value equality, and unchanged original GEN quality gate.

For these two parents, attaining a valid upper bound on every graph establishes the optimum of the average initial utility over this fixed family. This does not prove the numerical solver found the exact minimum-norm head. The numerical KKT residuals are not used as the value-optimality proof.

For an outer system `A delta >= b`, any nonnegative multiplier vector gives the lower bound
`L(lambda) = b^T lambda - ||A^T lambda||_2^2 / 2`.
The exclusion check is the strict exact inequality `L(lambda) > ||Q_parent||_2^2 / 8`. The full integer numerators and denominators are retained in the result JSON.

| Fit | Outer lower bound, approximate | Original half-squared-radius bound, approximate | Exact inequality |
| --- | ---: | ---: | --- |
| 37 | 0.5403720977562632 | 0.21025840456725498 | Strictly greater |
| 53 | 0.2949534994030081 | 0.22549397181824551 | Strictly greater |
| 71 | 0.5499858547451428 | 0.1981808011246239 | Strictly greater |

These displayed decimal ratios are explanatory approximations. The recorded certificates compare exact fractions. The fit-53 upgrade uses only the actual nonzero multiplier support: all involved required support decisions have unique Bellman-optimal actions. Fits 37 and 71 have relevant optimal ties, so excluding the recorded cells does not exclude another upper-attaining policy. None of these certificates says that smaller improvements are impossible.

## Full cost and process outcome

The complete owned scientific process used 5.925821 CPU seconds and 8.560440973000368 wall seconds, including same-process staging, qualification, parent phases and artifact packaging. Maximum resident memory was 328772 KiB. The five waited parent phases sum to 2.776344999999999 CPU seconds; this smaller number is not substituted for whole-study cost.

| Work | Completed total |
| --- | ---: |
| Original cached-head forward calls | 160 |
| Candidate cached-head forward calls | 64 |
| Total cached-head rows | 98,778 |
| Original plus candidate binary64 policy DPs | 224 |
| Fixed-B exact Bellman DPs | 160 |
| Independent exact candidate policy DPs | 128 |
| Independent exact candidate occupancy passes | 64 |
| Numerical optimizer calls | 5 |
| Active-set pivots / SVD calls | 395 / 390 |
| Materialized affine rows / matrix entries | 3,679 / 540,813 |
| Neural gradients / hidden forwards / new worlds | 0 / 0 / 0 |
| Production promotions | 0 |

The complete work objects also preserve 4,128 exact dot enclosures, 385 exact single-row dual checks, 19,257 exact dual products, scan work, serialization and radius checks. Attempted and completed counters retain their original names.

The owned terminal is SUCCEEDED, with the entire process group reaped and cleanup confirmed. All five parents finished. There is no eligible NOT_RUN suffix and no second job. The two initial transport observations were UNKNOWN and remain recorded; the later reconciliation used the original identity and payload. No unsupported zero-cost claim is made for transport observations.

Outer-process cumulative CPU is 0.072642 seconds. Source preparation recorded a cumulative 0.024255-second prefix of that same process before exec, so it must not be added again. Separate archive readback used a cumulative 0.050665 CPU seconds and 0.04772947300079977 post-import wall seconds; final save/teardown was not separately measured. It made no model or solver call. Earlier method-development experiments and input packaging are not reset to zero by this execution report.

## Independent artifact verification

The 723238-byte RESULTS.zip has SHA256 `285c15756af6ac016aeaac43b218f99316672cfacad66d3229c5be1db46ac88a`. All 135 data members and the manifest were independently read and checked. Nested receipt and ledger bytes equal the original external artifacts. All five nested parent results agree both with their original byte hashes and the receipt objects.

The independent readback also rechecked the three rational inequalities by exact integer arithmetic. This is distinct from the original in-study computation binding multipliers to the necessary rows. It does not claim to have rerun that computation.

[SCIENTIFIC_JOB1_RESULT.json](SCIENTIFIC_JOB1_RESULT.json) contains all public scalar, hash, rational-certificate, solver and cost records. It is a compact JSON re-encoding of the verified public extract, not the raw private JOB_RECEIPT. [ARCHIVE_READBACK.original.json](ARCHIVE_READBACK.original.json) preserves the exact original public readback bytes. [PROVENANCE.json](PROVENANCE.json) records both encodings and their hashes. Raw weights, matrices, graphs and operational host records remain private.

## Relation to prior evidence and remaining work

The [earlier fixed-B envelope](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7429) relaxed shared-head representability and the parameter ball. The current study resolves reachability for two actual parents and gives precise exclusions for three recorded cells. It closes a larger gap than the earlier single-positive-target edits on these GEN inputs.

The [prior active-set study](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7412) improved all five parents on GEN, so the three current exclusions cannot be read as inability to improve those parents. The [frozen BP comparator](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7417) also improved its soft objective and produced large average gains in three parents, but every candidate failed the original tail gate. It has not been retrained here. The current study has a different predeclared CPU ceiling; this is not a newly matched-budget training comparison.

The [single fresh-world confirmation](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7424) previously rejected generalization claims for the earlier edits. The two new heads have not been tested on a new independent world cohort. Their substantial old-GEN gains must not overwrite that negative result.

Next discriminating questions are whether optimal ties permit other upper-attaining cells for fits 37 and 71, what certified best value remains for fit 53, and whether the unchanged frozen representation imposes any independent alias obstruction. No additional worlds, candidates or optimizers were run to write this report.
