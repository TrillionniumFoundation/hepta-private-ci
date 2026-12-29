# Residual-controller assessment summary V2

## Bounded change

This opt-in reader corrects P3: the saved V1 aggregate counted only heldout
contexts, although its name could suggest all triggered items. The original
assessment, model, training, qualification, freeze and manifest remain unchanged.
V2 aggregates heldout and known-regression items separately and together.

The format contract is fixed to commit
`10d5dcf4e7b077aa16a666fb6c2e5fed6e8b13e0`: four ordered seeds 291201–291204,
36 ordered heldout contexts and final known-regression context 36. Required inputs
are ASSESSMENT.json and ACTOR_EVALUATION.npz. The reader checks required fields,
completion, types, seeds/order, context identities, array dimensions and finite
float64 values. It checks saved trigger/target flags against raw/refined observed
gaps, with absolute 1e-12 tolerance only for duplicate numeric representations;
both representations must separately agree with the target threshold.
The trigger is raw gap > 0.005; the target is refined gap <= 0.00001.

The three required NPZ arrays are contexts, raw_observed_root_budgeted_gap and
refined_observed_root_budgeted_gap. Other arrays, model outputs, trained weights,
training identity and upstream qualification are not recomputed or independently
authenticated. Input hashes identify exactly the bytes summarized. The original
training and weight SHA fields are checked for format and reported, not reverified.

## CLI

From the repository root, use immutable Git objects without materializing originals:

```sh
python3 -B experiments/multimodal_output_portfolio/residual_controller_20261229/assessment_summary_v2.py \
  --git-commit 10d5dcf4e7b077aa16a666fb6c2e5fed6e8b13e0 --repo . \
  --output-dir research/cell_system_review_20261229/assessment_summary_v2/new_run
```

Alternatively supply --assessment FILE and --actor-evaluation FILE. The output
directory must not exist. Valid input writes SUMMARY_V2.json and RUN_RECEIPT_V2.json;
the receipt binds input bytes, reader SHA, command, Python/NumPy versions and output
SHA. Exit 0 means the summary was produced, even if a target failed; callers must
inspect all_triggered_refinement_targets_passed. Exit 2 rejects incomplete,
inconsistent or unsupported input, or an output error. Validation happens before
creating the output directory.

A complete input with zero triggered items has verdict not_applicable and pass
boolean false. Missing input is an error, never this empty-set case. Optimizer
success is counted separately from the saved target-gap predicate. The source V1
aggregate is reported as a legacy heldout-only field and does not decide V2.
The original raw-primary gate is separately retained: a refinement summary does
not approve actor adoption.

## Evidence boundary

Sibling tests mutate copies of the frozen inputs and exercise the real CLI.
The actual run only reaggregates saved JSON/NPZ. No model, training, SLSQP or DP
execution is invoked. New evidence belongs here; original qualification records
are not amended. Root owns final independent review, formatting and publication.

## Recorded local results

The saved-input run completed at 2026-12-29T09:48:09Z on Python 3.12.16 and
NumPy 2.3.5. It read the fixed Git commit above, not a moving branch or root's
working files. The command and exact inputs are in
actual_run/output/RUN_RECEIPT_V2.json; raw stdout/stderr and the outer command
receipt are in actual_run/.

| Scope | Items | Triggered and passed | Untriggered | Target failures |
| --- | ---: | ---: | ---: | ---: |
| Heldout | 144 | 113 | 31 | 0 |
| Known regression | 4 | 4 | 0 | 0 |
| Combined | 148 | 117 | 31 | 0 |

The combined target boolean is true. The saved raw-primary boolean remains false.
The original recorded run's aggregate verdict does not change; the fix closes its
scope omission for the same format when a known-regression target fails.

All 14 sibling tests passed, zero skipped, in the recorded unit_tests/ run. They
include a known-only failure through the CLI, heldout failure, explicit no-trigger
semantics, missing fields/arrays, seed order and dimensions, inconsistent or
nonfinite data, and refusal to overwrite outputs. Tests require the fixed Git
objects and NumPy; they do not fetch inputs or install dependencies.

## Reviewable commit groups

SOURCE_MANIFEST.json lists each new file and its SHA-256, and the exact groups:
S1 reader + this contract/results note; S2 sibling regressions + command recorder
and test evidence; S3 actual reaggregation evidence + manifest. Each group is below
500 added lines. No commit, push or formatter was run by this worker.
