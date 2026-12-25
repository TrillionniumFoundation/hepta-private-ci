# Independent exact PMF aggregation review

This reviewer reads a completed, frozen evaluation. It performs no fitting,
world generation, model inference, trading, deployment, or Library upload.
Only the Python standard library is required. Private inputs stay in place;
the output contains aggregate metrics, hashes and qualifications, not PMF rows,
state rows, private paths, or enormous rational numerators/denominators.

## Portable invocation

Run from the directory containing `verify_pmfs.py` and `REVIEW_PINS.json`.
The directory arguments below are placeholders for existing authorized inputs.
Use a fresh output directory; the output file is created exclusively.

```bash
python3 -B verify_pmfs.py \
  --evaluation EVALUATION_DIRECTORY \
  --reference SCIENTIFIC_REFERENCE_DIRECTORY \
  --source ACTION_EVALUATOR_SOURCE_DIRECTORY \
  --fit-directory FROZEN_FIT_DIRECTORY \
  --fit-input CONSTRAINTS.private.npz \
  --output REVIEW_OUTPUT_DIRECTORY
```

The fit directory contains `SOURCE.py` and `ACTION_FIT.zip`. When moving an
authorized private input tree, use `--dataset`, `--prepared`, and `--prior-fit`
to override its original manifest locations. The scientific reference also
binds the small original value-core source; its original location must remain
available. No model checkpoint is opened or hashed by this reviewer.
`REVIEW_PINS.json` fixes the completed run being reviewed; it does not claim
external attestation or an independently timestamped commitment.

## Different exact CVaR algorithm

The original routine sorts rewards and accumulates the worst 5% of probability
mass. This reviewer coalesces equal loss atoms, constructs the **full loss CDF**,
and finds its lower 95% quantile `t`, with exact atom-tie inequalities. It then
computes `t + 20 * E[max(loss - t, 0)]` over the full distribution. Common integer
denominators accelerate exact `Fraction` arithmetic; no floating-point value
participates in the metric, quantile, hash, or budget decisions.

The equal-world mixture is `sum(world PMF) / 177`. Checks cover all 12 labels
under both laws, every local mass and mean, pooled mass one, 144 original
metric hashes, display enclosure consistency, and the original 96 E6 budget
booleans. The reviewer also computes all four budgets against the actual parent
`zero159`. `J = mean - CVaR95/4 - calls/100`; `F_eta` and its gap are checked too.
Budget comparisons retain the strict `J` improvement rule. No candidate is
selected from the results.

The identity encoding is the original scalar format: sign byte, unsigned
eight-byte big-endian numerator-byte length, absolute numerator bytes,
denominator-byte length, denominator bytes. Zero has an empty numerator byte
sequence. Only the SHA-256 and display value are emitted.

## What this establishes and what it does not

Input/source pins, fitted F64 parameter bytes and exact radius, prepared-world
identity, ordered fee-state keys, all frozen action pins, action legality, E6
and teacher action identities, and total 177/80,425 counts are checked without
replaying F64 forwards. The full-model PMF construction and state graph are not
reexecuted. Calls, fees and completion are independently **aggregated from saved
per-world expectations**, not derived afresh from payoff-only atoms.

The original output has no separately frozen PMF hashes. This review records
an ordered digest of the actual PMF bytes and compares all exact aggregate
identities with the pinned original result. The digest is a review-time record,
not a retroactive original pin. The evaluator's helper `build_constraints` is
not separately pinned in its original frozen metadata. Ordering declarations
and source structure are not a runtime execution trace.

The CPU limit is 24 seconds soft / 25 seconds hard, with 512 MiB address space
and a 60-second wall alarm. No dependencies are installed. Original fit
backpropagation/fallback metadata is retained and explicitly attributed to the
frozen fit record; analytic surrogate derivatives are not described as zero
gradients. The evaluation is descriptive on already exposed development cases,
not a holdout claim or production admission.

## Completed direct-ray and matched-Adam extensions

`verify_ray_pmfs.py` reviews all 10 frozen direct-ray program labels plus 3
controls. `verify_adam_ray_pmfs.py` reviews all 8 matched-Adam program labels
plus the same 3 controls. Duplicate weight programs remain separate labels.
Both import the unchanged exact numerical functions in `verify_pmfs.py`; neither
imports or executes the original evaluator's metrics, model, or search code.

The first and direct-ray reviews were frozen before adding their successor
adapters. `FIRST_REVIEW_FREEZE.json`, `DIRECT_RAY_REVIEW_FREEZE.json`, and
`ADAM_RAY_REVIEW_FREEZE.json` bind each completed source/result pair. All three
reviews passed on their first execution; each used less than 3 CPU seconds.

```bash
python3 -B verify_ray_pmfs.py \
  --evaluation COMPLETED_DIRECT_RAY_EVALUATION \
  --reference SCIENTIFIC_REFERENCE_DIRECTORY \
  --source RAY_SOURCE_DIRECTORY \
  --search COMPLETED_DIRECT_RAY_SEARCH \
  --fit ACTION_FIT.zip \
  --previous-evaluation COMPLETED_ORIGINAL_ACTION_EVALUATION \
  --first-review FIRST_REVIEW_DIRECTORY \
  --output NEW_DIRECT_REVIEW_DIRECTORY

python3 -B verify_adam_ray_pmfs.py \
  --evaluation COMPLETED_ADAM_RAY_EVALUATION \
  --reference SCIENTIFIC_REFERENCE_DIRECTORY \
  --source RAY_SOURCE_DIRECTORY \
  --search COMPLETED_ADAM_RAY_SEARCH \
  --fit ACTION_FIT.zip \
  --previous-evaluation COMPLETED_ORIGINAL_ACTION_EVALUATION \
  --first-review FIRST_REVIEW_DIRECTORY \
  --output NEW_ADAM_REVIEW_DIRECTORY
```

For relocated authorized inputs, both ray adapters accept `--dataset`,
`--prepared`, and `--value-core`. The existing private manifests and artifacts
are required; none are bundled here. The first-review directory supplies its
frozen result and pins. The standalone adapters check their own declared label
counts and protocol variants, with their corresponding fixed review-pin file.

`COMBINED_REVIEW.public.md` includes both baselines, both laws and every ray label.
`STAGE_COSTS.public.json` separates reported raw fit-loop CPU from search and
F64/PMF evaluation CPU. Its sums cover explicitly listed computational segments,
not complete engineering end-to-end wall time. There is no overall 40x speedup
claim, no new candidate choice, and no new native or fresh-confirmation test.
