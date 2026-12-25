# Frozen development-test follow-up

This protocol is fixed after the preconditioned validation results and before
its test export. The test set was already used in the original research and
in this session's baseline experiment. These results are development evaluation,
not a new blind holdout, confirmatory generalization test or benchmark claim.

Keep all nine trained models: seeds 1103, 2207 and 3301 crossed with confidence,
state and blind arms. Preserve the original actor and all five static routes
for every seed. Export and score both stochastic and greedy policies; retain
all metrics, including unselected or unsuccessful configurations.

The headline mode for every arm and the original actor, and the reference
static route, come exclusively from the existing validation/selection.json.
Use its exact published bytes. Do not reselect modes, routes, seeds or models
using test outcomes. No new training, statistics, thresholds or hyperparameters.

Run the unchanged parent run_evaluation.py in two separate stages:

```bash
python ../run_evaluation.py export --bundle B --training T --split test --output E --selection V/selection.json
python ../run_evaluation.py score --bundle B --training T --split test --output E
```

Export reads observed test inputs and writes the complete 320-leaf laws first;
score may read targets only after verifying that export manifest and its hashes.
Retain raw stdout/stderr, exit status, manifests, selection, per-input metrics,
and every policy summary. On failure preserve the attempt; do not overwrite it.
Report paired utility, quality and MAC differences against the validation-chosen
static route, plus all ablations. Keep the limited digits task and reused-test
qualification explicit; do not infer all-modality or global optimality.
