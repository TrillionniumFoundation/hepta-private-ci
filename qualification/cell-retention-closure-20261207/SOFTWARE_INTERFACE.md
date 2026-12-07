# Software outcome retention interface

This interface consumes `hepta.software-feature.v1` rows produced by the separate
software executor and feature extractor. It does not establish that those model
or outcome executions happened: retain their original receipts and independently
verify the hashes. The unit tests use explicitly named contract fixtures.
Encoder identity requires all eight fields, including `backend_sha256` committing
torch/transformers versions, implementation and extraction-code hashes, dtype,
TF32 setting, attention implementation and device. Backend changes invalidate
restoration and final inference even when weights and prompt hashes match.

```python
from hepta_cells.retention import MacBudget, RetentionBank
from hepta_cells.software_retention import (
    BoundSoftwareBank, admit_training_pair, load_software_panel,
)
from hepta_cells.software_training import fit_stable_budget, optimizer_state
import json

train = load_software_panel("train.jsonl", expected_split="train")
development = load_software_panel("development.jsonl", expected_split="development")
training, validation = admit_training_pair(train, development)
identity = json.loads(train.encoder_json)
initial = BoundSoftwareBank(RetentionBank(train.width, 1, ("numeric",), 11), identity)
state = optimizer_state(("numeric",), geometry="function_space_private")
fitted, receipt = fit_stable_budget(initial, training, state, MacBudget(1_000_000))
state = receipt["optimizer_state"]
candidate = fitted.register_task("sequence", owner_task="numeric", layout="separate")
```

Select shared/replay or `.split(context)` proposals with the existing
`choose_candidate` on `validation`, charge all alternatives, and checkpoint each
stage. The example's numeric budget and learning rate are illustrative, not a
validated choice for arbitrary unnormalized language-model hidden states.
The example uses a genuinely isolated rank-one function. A shared multi-context
proposal requires the factor optimizer; the direct `Monolith` uses its own linear
step with `geometry="factor"`. A shared owner cannot be rewritten with a private
function-space update. Save the returned optimizer state together with each model.
Training uses the supplied feature values converted to FP64, with no projection,
normalization or whitening. Fix any optimizer/scale choice using training and
development only and commit it into the training-plan digest.

Only public `context` values route to heads; `task_id` never does. Import rejects
confirmation rows, mixed encoders, replayed operations and train/development
source-group overlap. Give the independent confirmation file only to an evaluator
after sealing selected models. A source group denotes the producer's complete
template plus parameter-generation rule, not an individual sampled program.

`BoundSoftwareBank` also accepts the task-conditioned `Monolith` comparator.
Its actual parameter count remains visible; no dummy weights equalize counts.
`.infer(context, features, encoder_identity=identity)` explicitly returns
`unknown_context` or `untrained_context`; trained output is raw, uncalibrated
goal-error regression, not a calibrated probability or authorization to act.

Checkpoint with `.checkpoint(path, cursor=3, plan_sha256=plan_digest)`. Restore
requires the exact encoder identity in addition to both manifest and plan hashes.
The checkpoint records SGD step counts; this optimizer has no momentum state.
`qualify_next_use` accepts `kind="software"` and `encoder_identity` in its
specification and exercises the existing experimental SQLite CellOwner, cold
receipt replay, and fresh inference. This path consumes committed feature vectors;
it does not reload the foundation model or establish native daemon adoption.

## Stable updates on unnormalized features

`software_training.fit_stable_budget(model, training, optimizer_state(schedule),
budget)` uses TRAIN-only MSE backtracking and preserves original feature values.
Every failed or rejected attempt pays its full analytic MAC reservation. Receipts
include each attempted rate, loss, parameter digest and accepted-update cursor.
`checkpoint_training` / `restore_training` bind the complete schedule, rate rule,
cursor and model state to the same training-plan and encoder identities.

This addresses numerical ascent, not comparative model efficacy. The preserved
`LOCAL_NUMERICAL_DEBUG.json` contains a failed initial accuracy expectation: after
60 accepted updates on synthetic features scaled by 100, the fixed rank-1 experts
had MSE 0.2431/0.2556 with 72,064 charged MACs, whereas the direct monolith reached
7.08e-11/3.05e-11 with 46,656 MACs. These are contract-fixture numerical diagnostics,
not real software outcomes or model features. The test checks actual descent and
exact resumed updates; no claim of matching the monolith follows from stability.
