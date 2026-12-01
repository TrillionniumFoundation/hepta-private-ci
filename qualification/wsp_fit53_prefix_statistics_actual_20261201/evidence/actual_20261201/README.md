# Fixed fit53: authenticated-prefix supplemental statistics

The one authorized statistical calculation completed successfully. None of the
eight predefined statistical gates passed, and none of the four empirical
no-large-loss checks passed. This is a failure to establish the proposed
improvement under this protocol. It is not a reverse hypothesis test proving
population deterioration.

The inputs are the complete, authenticated original batches 000–102: 4,096 IID
worlds and 2,496 OOD worlds. The original 8,192-world study remains
`INCOMPLETE_UNKNOWN_SUFFIX`. No unknown suffix was rerun, and this supplement
does not replace the original full-study confirmation.

## Four paired comparisons

The bad-tail column counts original differences strictly below the represented
binary64 value of −0.05. Mean and tail gates use the separately frozen
time-uniform processes, each with a strict threshold of 160.

| Domain | Paired contrast | n | Observed mean | Bad-tail count | Mean gate | Tail gate |
| --- | --- | ---: | ---: | ---: | --- | --- |
| IID | EDIT-KEEP | 4096 | -0.000276731586328412 | 370 | No | No |
| IID | EDIT-GD128_EIGHTH | 4096 | +0.000218220773611709 | 193 | No | No |
| OOD | EDIT-KEEP | 2496 | -0.000521412830979718 | 62 | No | No |
| OOD | EDIT-GD128_EIGHTH | 2496 | +0.000650600696494289 | 39 | No | No |

EDIT is lower than KEEP in the observed paired mean in both domains. Its
positive point means against GD128_EIGHTH do not establish statistical
superiority. All four empirical “no observed loss below −0.05” checks fail.
The reported paired means are reductions of the original per-world difference
words; they are not new subtractions of rounded aggregate utility means.

## Four-arm descriptive means

GD128_FULL is retained as the predeclared descriptive comparator. These means
do not introduce additional tests or an arm-selection rule.

| Domain | KEEP | EDIT | GD128_FULL | GD128_EIGHTH |
| --- | ---: | ---: | ---: | ---: |
| IID | 0.210528693551858 | 0.21025196196553 | 0.191523138088117 | 0.210033741191918 |
| OOD | 0.114535833108187 | 0.114014420277207 | 0.108774960030923 | 0.113363819580713 |

## Costs and scope

The 103 original science owners recorded 2,055.180081 CPU seconds. Their
independent original readbacks recorded 516.989389 CPU seconds. These are
historical costs, not new computation. The new recovery/collection recorded
16.974617 transport-child CPU seconds and 28.668745 collection-child CPU
seconds, with 419.3846100149967 seconds for the transport sequence. Sealing,
controls, preparation and packaging remain separately recorded.

This new statistics owner's external wait4 measured 0.445571 CPU seconds;
the launcher's own CPU was 0.025337788 seconds and elapsed wall time was
0.4809049970062915 seconds. The nested owner/body measurements are not added
again. Final receipt writing/interpreter exit have the recorded small
unmeasured tail. Whole-output readback used 0.033737997 CPU seconds and
0.02289655400090851 wall seconds before its final receipt.

The new arithmetic included one statistical-family call over 13,184 original
paired words and descriptive aggregation of 26,368 original utility words.
There were zero new model, hidden-feature, head, DP, solver or candidate/alpha
selection calls. This is new exact statistical arithmetic, not a model rerun.

## Evidence and limitations

The scientific archive contains nine members including its manifest. Whole
archive SHA, every member CRC/SHA, standalone bytes, eight frozen source files,
the three original inputs, official exit0, wait/reap and ECHILD cleanup were
verified. `STATISTICS.original.json` retains all exact means and integer
certificate commitments; `SUMMARY.json` and `COSTS.json` preserve the full
source/request/output identities and disjoint cost scopes. Private word files
remain in the private artifact package.

Any time-uniform interpretation remains conditional on the original sampling
hypotheses and the processes fixed before quality disclosure. No production
adoption is licensed. The independently frozen 48-support projection method
was not adjusted using this readout, and its original-data solve has not run.
