# HCSN explicit-CE native quality protocol — v1

2026-12-09 (user date). Frozen before the new CE solver results are read and before
any new native quality evaluation. This extends the fixed 18-fit solver protocol.
No original study file or production model is changed.

## Prior knowledge and exact scope

The original PenDigits public test has already been inspected in previous work.
Its source bytes were additionally read for SHA identity while preparing this
protocol; no labels were decoded, candidate forward run, or model decision made
in that preparatory read. This is a fixed public-test regression, not a new blind
test. Historical CE winners are fixed as original `h48_ce_bp_l0` and
`h48_q48_ce_bp_l1`; both are comparators and never enter new selection pools.

Read all 18 terminal attempts and verify their complete sealed files, identifiers,
starting point, objective, lambda, source identities and physical head bytes.
Missing or incomplete attempts block selection; a genuine failed fit is retained
as a terminal failed attempt and excluded from quality candidates. A finite
`not_converged` return is retained as descriptive quality evidence under the
original protocol's finite-return rule. It cannot establish equal-solution speed.

## Native train-side score and calibration

Use the pinned original native binary, SHA256
`80db3140a234dfc211cfd1fc22cedd560efa215264d4b2a5e6adf9c8d4d2106c`,
and original pinned common.py SHA256
`5ab6c835e8a4bf44bb86eab0f1a5776a1fd0e272b842a4164b93152d2e6ed9b3`.
No NumPy dot product substitutes for native F32 FMA scoring. H96 first executes
the original H48 dot plus bias, then the independent Q48 dot and final addition.

For each admitted raw new head and the shared raw parent: native-score all 7494
train-side rows, retain raw logits, fit/validation metrics and represented-F32
physical parameter changes. Fit a positive alpha using exactly the old 64-update
golden-section protocol on the 5995 fit rows, log-alpha range [log(.01),log(100)],
and 68 objective evaluations. Materialize the product of represented F64 alpha
and represented F32 parameter with the old exact one-round ties-to-even code.
Native-score the materialized calibrated head; record the discrepancy from
ideal alpha times old logits. Calibration is not claimed to globally optimize
actual machine NLL. The 1499 validation rows do not set alpha.

Also native-score the two fixed historical CE heads as raw comparators, without
recalibration. All input/model/source paths remain read-only.

## Selection and matched comparisons

Primary selection is the original rule, within each of the six structure×method
groups: new eligible raw/calibrated heads for its three fixed lambdas plus raw
and calibrated parent, choose the total minimum
`(validation NLL, -validation correct, lambda_index, calibrated_flag, candidate_id)`.
Parents have lambda_index=-1. A separate descriptive condition records whether
NLL is below raw parent and correct count is no lower; it never changes the winner.

In parallel, freeze a converged-only selection for each group using the same rule
after excluding new candidates whose *raw solver* failed the independent 1e-8
gradient gate. Parent remains a comparator, not evidence that a solver converged.
Calibration does not change whether the underlying solver converged and need not
retain the original penalized CE stationary point. Therefore matched solver speed
and objective claims refer to raw same-lambda solutions before calibration.

For every family and lambda, retain three pairwise raw solver comparisons:
objective gap, gradient gates, parameter/F32 differences, native train argmax
agreement and logit difference. A same-quality timing comparison is eligible only
when both raw solvers genuinely converge and objective agreement is established;
native prediction differences remain reported rather than inferred away.

## One fixed final regression panel

Before any new public-test model execution, freeze all selection metadata,
head bytes, train-side outputs, calibration values, source pins and the complete
evaluation list. The final panel is the union of:

1. raw and calibrated parent;
2. every admitted new raw head (at most 18), so same-lambda argmax equality is
   measured without selecting a favorable lambda after seeing test results;
3. the six primary selected winners and six converged-only selected winners;
4. the two pre-existing historical CE winners.

At most 34 identities are possible; identical head hashes are evaluated only once
and aliases recorded. No new alpha/lambda/features/winner is chosen from results.

Run full native replay on all 7494 train-side inputs and 3498 original public-test
inputs. For train-side data require bitwise equality to cached native head scores.
The original evaluator checks unchanged parent state prefix, event-count parity,
H48 original/instrumented parity, and H96 expression ordering. Save actual model
copies/Q coefficients and verify the evaluator's physical-model hash.

Report accuracy, NLL, Brier, ties, per-row native logits, paired rescues/regressions
versus raw parent and fixed historical CE, and same-family/same-lambda argmax/logit
agreement across all three solvers. The two unchanged historical CE heads must
reproduce their old correct counts 3307 and 3319 out of 3498; disagreement blocks
a claim of evaluator equivalence. All failures remain in the outcome record.

Count all full native forwards and cached-head rows, calibrations, and wall time.
No GPU-energy, full-model pretraining, unseen-distribution, trading-profit or
whole-network BP-replacement conclusion is licensed by this small readout study.
