# Shared-objective macro replay research module

This module implements the continuation approved after the sealed calibrated
study failed the new-task proper-score baseline. It does **not** generate formal
data, calibrate models, select checkpoints, qualify owner admissions, or claim
improved confirmation results. Seeds 2026122091–2026122098 are reserved for root's
published and externally frozen protocol. Previous evidence remains immutable.

## Files and API

| File | Responsibility |
|---|---|
| `learning_core.py` | Public features, release masks, task weights, stable BCE, preflight budgets, cost ledger, ordinary26 ridge GD |
| `neural_fit.py` | Complete MEM/GRU/Adam state, immutable-source cloning, parallel versus actual-updated-peer gradients |
| `verify_fixture.py` | Independent GRU finite differences and Adam equations; mathematical, budget, masking and restoration fixtures |
| `protocol.json` | Fixed information, objective, budgets, outputs, primary, stage barriers and interpretation |
| `METHOD_REPAIR_PROPOSAL_ZH.md` | Root-cause hypotheses and mathematical rationale |

All inputs are arrays already released by the caller. Both heads derive features
only from the same public six-frame episode and task context.

```python
from learning_core import Budget, prepare_batch, fit_linear, linear_budget
from neural_fit import initial_pair, fit_pair

warm = prepare_batch(old_episodes, old_labels, {0: 1.0})
replay = prepare_batch(all_88_episodes, all_88_labels, {0: 0.5, 1: 0.5})
source, warm_receipt = fit_pair(initial_pair(seed), warm, 64, "parallel_joint",
                               Budget(8192, 18424256))
parallel, p_receipt = fit_pair(source, replay, 128, "parallel_joint",
                              Budget(22528, 50789848))
coupled, c_receipt = fit_pair(source, replay, 128, "coupled_joint",
                             Budget(22528, 50789848))
ordinary_source, o_warm = fit_linear(np.zeros(26), warm, 128,
                                    Budget(**linear_budget(64, 128)))
ordinary, o_new = fit_linear(ordinary_source, replay, 256,
                             Budget(**linear_budget(88, 256)))
```

The orchestrator must enforce roles, release clocks, namespace uniqueness,
saved panels and external stage pins. `fit_pair` clones all parameters and Adam
`m`, `v`, `steps`; all training forward/backward calls operate on the clone.
`arrays()` and `restore(saved, config)` preserve the complete state. Identity
includes the optimizer, not just prediction weights. Every episode prediction
starts from fresh zero recurrent state, as in the original model.

An all-zero release mask is an explicit no-op: no parameter movement, no Adam
clock movement, no ridge-only update, no training products. A nonempty batch
missing a positive-mass task is rejected instead of changing the target mixture.
Formal batches use all 64/24 released labels; masking is a functional boundary,
not a way to select favorable training rows.

## Matching and accounting

Every learned arm has **8192 warmup and 22528 replay gradient-loss row visits**.
Terminal observations add 64 and 88 diagnostic label visits. Total including
those observations is **30872**, not 30720. A neural cycle actually computes two
losses; ordinary GD computes one per iteration. The loss trajectory reuses those
necessary pre-update losses and adds one charged terminal observation. It does
not scan an undeclared validation panel each cycle.

For `n` rows, counted dense multiply-reduce terms are:

- parallel cycle: `4474*n + 278`;
- coupled cycle: `4496*n + 278`;
- pair terminal prediction/objective: `1265*n`;
- ordinary gradient iteration: `53*n + 52`, plus one phase geometry calculation
  of `27*n` and one terminal observation of `27*n + 26`.

The 278 term is the actual GRU gradient norm. Weighted-loss dots and row/parameter/
gradient norms are counted. Elementwise activations, additions and optimizer
arithmetic are outside dense MAC; their update/parameter/forward counters remain
explicit. This is algorithmic accounting, not hardware FLOPs, energy or memory.

Warmup costs 18,424,256 neural MAC and 444,314 ordinary MAC. New ordinary costs
1,212,074, parallel 50,542,040, coupled 50,789,848. Shared neural warmup is executed
once: **121,412,532 per case**, **2,913,900,768 across 24 cases**, before calibration,
confirmation, persistence and independent verification. Per-arm standalone costs
also attribute warmup to each arm; do not mix that table with the actual execution
ledger. These are information/gradient-row matched controls, not equal actual
compute. Unused budget is never spent on padding.

Completed products and a failed GRU call's unknown partial-work upper bound are
different fields. `incomplete_dense_mac_upper_bound` is never added to completed
`dense_mac`. Failure exceptions retain the executed prefix in `receipt`; a
whole-candidate budget rejection happens before any update.

## Qualification

From the repository root:

```bash
PYTHONPATH=scripts:research/seven_cell_audit_20261220_continuation/learning_method \
python research/seven_cell_audit_20261220_continuation/learning_method/verify_fixture.py \
  --output /absolute/path/to/a/new/fixture-directory
```

The fixture constructs sinusoidal observations and fixed labels, without importing
or calling the formal generator. It snapshots exact sources, retains failures,
and refuses to overwrite an existing directory. Its independent oracle implements
GRU forward, loss and Adam equations; finite differences cover all 278 GRU values.
It verifies old/new peer choice, nonzero Adam state, unchanged parents, weighted
ridge descent, two-logit factor two, partitioned Jacobi equivalence, zero masks,
budget rejection, and a full 64/24 fixed-iteration run with checkpoint restoration.
Analytic duplicate-expert and task-mixture examples illustrate possible failure
mechanisms; they do not attribute the previous study's outcomes to one cause.

## Formal orchestration boundary

All 24 fits and source restores → external candidate pin → calibration release
and profile restores → external calibration pin → confirmation. Save arrays,
model/optimizer identities, per-step receipts, source closure, actual clocks,
bytes and all failures. Calibration reuses the previous frozen scalar-alpha
routine. Raw/calibrated outputs, genuine uniform and frozen joint source remain
visible. Historical results are not pooled with new seeds. The fixed primary is
**new-task calibrated coupled-minus-uniform NLL**; Brier and the strong controls
are predeclared secondary results. No runtime admission is inherited.
