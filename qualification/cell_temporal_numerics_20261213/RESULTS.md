# Temporal coarsened-label numerical correction

## Scope and exact source

The baseline is `962e8614fc5e94861a31db8925b08f995adb5cf6`.
The corrected implementation and regression tests are committed as
`7b6a83d0f0784da6ff536bc8fc89cb3cf7bbaba5`. These are local CPU measurements,
not a GitHub Actions, Colab, Kaggle, native daemon or production qualification.
Historical experiment inputs, source pins and original results are unchanged.

The baseline's documented three-module command passed **17 tests**. Its README
still said 16. The six new numerical tests exposed **28 failing subcases** in the
original temporal kernels. With the correction, the explicit four-module suite
passed **23 tests**, including the original BPTT, optimizer checkpoint and
seven-lineage owner/adoption/restart regressions. The clean-commit execution
record reports 23 passed, 0 failed, and unchanged clean source before and after.

## Reproduced defect and correction

Set all model parameters to zero except output bias `[40.0, 0.0]`, provide a zero
episode/action, and allow only the first category. The original PRED-1 and CfC
implementations computed:

- loss `0.0`, although `log1p(exp(-40)) = 4.248354255291589e-18` is representable;
- output-bias gradient `[0.0, 4.248354255291589e-18]`, instead of opposite tails;
- a different loss after subtracting the same constant from both logits.

Both paths subtracted two log partitions and two near-unit probabilities. This
lost the small excluded-event mass. The same problem affected partial labels,
where several categories are allowed. It was absent from the already corrected
semantic-head implementation, which has a different single-label objective.

Let `A` be the sum of exponentials over allowed categories, and `B` the sum over
excluded categories. The same mathematical objective can be evaluated as
`log1p(B/A)`. Writing `rho = B/(A+B)`, the logit derivative is
`-rho * P(i | allowed)` on allowed categories and
`rho * P(i | excluded)` on excluded categories. The shared helper computes the
log-mass ratio after a common logit shift and avoids normalizing an empty
excluded event. An all-allowed row has exactly zero information.

`hepta_pred1.models.coarsened_nll_and_gradient` now supplies both the PRED-1
models and CfC. This is a numerical implementation correction, not a change to
the intended statistical loss, optimizer, architecture or data split.

The independent oracle uses direct scalar exponentials, probabilities and
derivatives at **800 decimal digits**, rather than repeating the float64 helper.
Tests cover margins 40/80/700; several allowed categories; tied logits; confidently
wrong events; one category; sample weights and a zero-weight row; common logit
shifts; gradient conservation; all-allowed batches preserving Adam state; and
actual isolated TemporalKernel proposals retaining their parent parameters.
The existing all-parameter finite-difference tests cover recurrent BPTT.

## Retained owner closure experiment

Both the original and corrected sources ran the actual bounded
`hepta_cells.population_closure` experiment. Complete model arrays, SQLite
journals, producer observations, qualification reports, subprocess records and
receipts are retained in `OWNER_CLOSURE_RUNS.tar.xz`.

| Quantity | Original source | Corrected source |
| --- | ---: | ---: |
| MEM parent NLL | 0.6931471805599453 | 0.6931471805599453 |
| MEM candidate NLL | 0.1640689840064376 | 0.1640689840064376 |
| PRED parent NLL | 0.7633060857223191 | 0.7633060857223191 |
| PRED candidate NLL | 0.00027536574765332284 | 0.0002753657476533225 |
| Original observations consumed | 24 | 24 |
| LEARN / ACT tool invocations | 2 / 1 | 2 / 1 |
| Receipt replays without another invocation | 3 | 3 |
| External effects | 0 | 0 |

Each run used distinct parent/evaluator/resume processes. The new PRED candidate
has different parameter identity, as expected after a numerical change; it was
freshly trained, evaluated and adopted. The tiny NLL difference is not evidence
of a practical task gain. This finite sign-of-cue task is an engineering
regression, not seven learned competencies, independent new-task generalization,
native adoption, or recursive self-improvement.

## Reproduction and evidence

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONPATH=scripts \
  python3 -B -m unittest hepta_pred1.test_models \
  hepta_cells.test_dependency_integration hepta_cells.test_semantic_numerics \
  hepta_cells.test_temporal_numerics -v
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONPATH=scripts \
  python3 -B -m hepta_cells.population_closure --output /new/attempt-directory
```

`SOURCE_IDENTITIES.json` binds original and corrected source bytes.
`MANIFEST.json` binds the retained evidence files and archive members.
`RAW_TEST_LOGS.tar.xz` preserves original test output bytes, including the baseline
failures and the log named by the clean execution record.
`CLEAN_SOURCE_EXECUTION.json` is a local invocation of the repository's execution
recorder on the clean corrected commit, with no GitHub run ID. An earlier
recorder invocation lacked source/tested SHA environment values; it was rejected
before starting tests and is retained separately as
`REJECTED_UNBOUND_EXECUTION.json`. It does not count as a passing execution.

The updated workflow includes the new numerical module and requires at least
23 tests. The README now identifies PRED-1's upstream restoration as historical;
the corrected `models.py` is no longer byte-identical to that upstream source.
