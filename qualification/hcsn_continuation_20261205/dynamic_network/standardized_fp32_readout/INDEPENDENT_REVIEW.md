# Independent review before fitting

Reviewed on 2026-12-05 by the weight-editing workstream, independently of the
runner author. This is a source/protocol review, not another empirical run.
No new population was generated and no candidate was fitted for this review.

## Outcome

No blocking correctness or information-separation issue was found in
`PROTOCOL.md`, `run.py`, or the imported evidence/archive helpers. The earlier
qualified `deployment_precision/backend.py` is reused unchanged; this review
does not replace its numerical qualification or mathematical review.

The protocol correctly identifies this as a post-primary experiment with a new
normalization and regularization prior. It preserves all earlier candidates
and their negative numerical results.

## Checks and implications

- The same four frozen architectures, three model seeds, 24 features and
  original 128/64 train/validation rows are used. The saved initialization is
  checked against the pinned initializer before conversion to FP32. The head
  supplied during feature extraction is zero and cannot affect the hidden
  recurrence.
- Actual FP32 hidden features enter fitting. Training mean and population
  standard deviation are computed in FP64 from those values, stored in FP32,
  and reused unchanged for validation/evaluation. Only exactly zero standard
  deviations are replaced by one. Invalid serialized scales stop the run;
  there is no hidden variance floor or additional tuning parameter.
- Normalization and selected-head inference use FP32 operands and require
  FP32 outputs. Head solutions are converted to FP32 before validation
  selection. Measuring their prediction errors against original FP64 labels
  in FP64 does not make the prediction path FP64.
- The augmented solver penalty is `sqrt(n * lambda)` on the 24 weights with
  zero penalty on the intercept. Its objective is therefore mean squared
  error plus `lambda * ||weight||^2`, as declared. All eight grid values use
  the same augmented SVD-based solver with `rcond=None`; there is no second
  truncation search. At lambda zero, the extra zero rows remain part of the
  declared solver's numerical rank threshold.
- Selection uses the first strict minimum of finite actual-FP32 validation
  MSE. Nonfinite serialized solutions/predictions cannot win. Original test
  arrays are not extracted during fitting. The parent experiment's already
  public-to-this-session summary is read for identity validation, including
  its historical test metadata, but none of those scores enters the fitting
  or selection calculation. This is not a blind audit of the original task.
- All 12 fitted candidates and their full grid archives are sealed before
  the evaluation phase can create its exclusive fresh-data-access marker.
  Source, primary data, fit records and candidate identities are rechecked.
  A second evaluation into the same directory is rejected by the exclusive
  marker rather than silently replacing results.
- Fresh ID seeds 65421/65423/65429 and OOD seeds 75421/75423/75429 are distinct
  from the earlier precision populations. Each seed's four architectures
  share exactly one population. OOD changes only message channels 0/2 and
  target amplitude by 1.5. It does not introduce a new task or new query rule.
- Storage accounting is explicit: 25 fitted head values, 48 training-derived
  normalization values and 240 fixed hidden values, excluding shared
  geometry. Calling the entire deployed candidate a 25-parameter model
  would be incorrect.

## Interpretation limits

This matched procedure can compare the four fixed representations under the
declared FP32 deployment and readout-learning rule. Standardization changes
the regularization prior, so its candidates must not be described as mere
precision conversions of the earlier FP64 candidates. An architecture can
remain sensitive to a finite grid or limited validation sample even when
the procedure is applied equally.

The fresh episodes are independent samples of the already studied synthetic
generator. Three paired model/data seeds do not establish broad statistical
or task-level superiority. Any advantage is confined to this task, feature
budget, numerical implementation and fitting rule. Frozen-feature least
squares does not train the representation, prove that weight editing replaces
BP for arbitrary tasks, or establish an end-to-end large-model speedup.

Only measured phase timings should be reported. Imports, development,
source review, copying and publication remain outside the runner timers.
The reviewer has not executed a duplicate fit or fresh evaluation.
