# Ordinary phase forecasts to an F32 cold-consumed candidate

This research adapter reconstructs four independent parameters of the existing
`phase_type_stem_20270101.Model` from five ordinary scalar probability forecasts.
The materialized artifact contains 25 F32 values because sensor emissions are
stored redundantly. It is a known finite C4 family experiment, not a method for
identifying arbitrary language-model weights from token input/output pairs.

## Frozen dependency and execution

The upstream consumer, independent SciPy oracle, simulator, original protocols,
and parent artifact are pinned to
`565e0daa7b861b4f1d2f731a4bc57c58f8fe5570`; `UPSTREAM_IDENTITY.json` lists exact
Git blob and SHA256 identities. The bootstrap reads the local repository or its
existing Git object, verifies all identities before copying, and never fetches
or overwrites different files. Python 3, NumPy and SciPy are required.

```bash
python support/prepare_frozen_source.py
python run_cold_workflow.py prepare --run-root NEW_RUN_DIRECTORY
python run_cold_workflow.py query-a --run-root NEW_RUN_DIRECTORY
# Transfer frozen programs, source/, and NEW_RUN_DIRECTORY to node B.
python run_cold_workflow.py cloud-b --run-root NEW_RUN_DIRECTORY
# Return B results to A, preserving the same candidate and source bytes.
python run_cold_workflow.py evaluate-a --run-root NEW_RUN_DIRECTORY
python run_cold_workflow.py finalize --run-root NEW_RUN_DIRECTORY
```

Every stage uses exclusive output creation. Choose a new run directory to
reproduce the experiment. `PROTOCOL.json` is written before teacher generation
or task labels and binds all scientific programs and relevant upstream files.
Do not change those files after freezing. Model artifacts remain offline.

## Identification and acceptance

From a fresh uniform initial state and an instantaneous sensor `+1` observation,
`q(t) = 1/2 + (a - 1/2) exp(-r*t) cos(r*t)`. Three sensor `q(0)` values identify
their accuracies. For the precise sensor at `t=0.5`, let
`u=(q(t)-1/2)/(a-1/2)` and `v=(q(2*t)-1/2)/(a-1/2)`;
then `z=2*u*u-v=exp(-2*r*t)` and `r=-log(z)/(2*t)`.

The solver receives only five ordinary forecasts and the explicit family and
precision contract. It does not import the consumer or read teacher parameters,
generation seeds, task labels, or hidden posterior states. An additional
`q(3*t)` is withheld from solving. Decimal outward intervals, actual stored F32
centers, unique rounding cells, and the original cosine phase must all agree
within the observation budget `2e-13`. Functional verification retains `2e-11`.
Separate subprocesses solve, materialize, cold-load, consume, and score.

Node B evaluates 6,000 new target-law episodes; A evaluates 6,000 new parent-law
episodes. The unchanged original simulator produces three groups of 2,000,
each with one final label per independent episode. Original scores and baseline
comparisons remain descriptive. The new preregistered empirical adoption rule
in `PROTOCOL_SPEC.json` separately tests target mean NLL gain and parent-law
mean/tail retention. The tail is the mean of each method's largest 5% terminal
episode NLLs within each group. Oracle mismatch under a different parameter law
is a diagnostic, not a task-quality gate. Failure produces `NoUpdate`.

The original model's serialization, identity checks, and cold-loading API are
inherited. This adapter adds the observation-to-artifact chain; it does not
claim those APIs as new. It uses no optimizer, native HIA, production deployment,
private user dataset, or general-model identification guarantee.
