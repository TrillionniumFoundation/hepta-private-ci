# Finite-horizon supervised edits for one HCSN cell

This extends the fixed-head single-step construction to a complete finite
trajectory of the existing moving-implicit cell. External numeric outputs
determine the desired margin/Risk trajectory; the planner then reconstructs
causal states, controls and features. [THEORY.md](THEORY.md) gives the exact
real-arithmetic conditions and failure cases. Existing neuron implementations
and earlier qualification records are unchanged.

## Interface

With this directory on the Python module path:

```python
from temporal import plan_targets, propose, make_evaluator

target = plan_targets(operator, editor.state.theta, inputs, initial, head, goals,
    feature_version="features.v1", feature_fn=feature_fn, mask=mask)
candidate = propose(editor, target, feature_version="features.v1", trust_radius=20.)
evaluate = make_evaluator(operator, target, retained_inputs, retained_initial,
    feature_version="features.v1")
decision = editor.accept(candidate, evaluate,
    features=target.features, before=target.before,
    feature_version="features.v1", evaluator_version=editor.evaluator_version)
```

`head` has rows margin, Risk, intercept; `goals` has shape `(time, outputs)`.
`mask` is a boolean vector selecting supervised times, or `None` for all.
Terminal-only supervision sets only its final entry true. The deterministic
`feature_fn(input_row, old_state)` convention matches the existing rollout.
The head, inputs, initial state and numeric goals are copied into immutable
arrays. Feature and evaluator versions remain caller-owned contracts.

The planner first runs the real baseline. For the masked output residual R
and head body A it computes D=RA⁺, with zero direction at unselected times.
One common alpha gives the ideal squared-loss decrease
`alpha*(2-alpha)*||D A||_F^2`. Every halving rebuilds the entire causal plan,
calling the existing strict inverse on each **planned old state**, then
recomputing that state's features. Unselected pairs stay fixed; this is an
extra sufficient restriction, not a complete terminal-control optimizer.

`propose` checks source/operator/feature identities, prior weights and rebuilt
planned features, then delegates to the existing
[preserved editor](../sequential_preserved_edit_20261227/README.md).
Physical reachability does not ensure that one shared affine weight matrix
fits all required controls. The fit can reject conflicting rows, exhausted
retention space, unresolved residuals or an excessive update.

For exact shared-control fitting, deterministic features and the same initial
state, induction proves that a free rollout follows the planned trajectory.
Numerical fitting is approximate. `make_evaluator` therefore recomputes every
task and retained state from the original starts; no planned states are fed
into its recurrence. A candidate still needs actual loss improvement and the
retention gate before the existing editor replaces its state atomically.

## Qualification

```bash
OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 python3 tools/hcsn/temporal_target_edit_20261227/qualify.py --output /tmp/hcsn-temporal-new.json
```

The output must not exist. `qualify()` returns the same JSON-compatible record
for a connected runner. Dependencies are NumPy, SciPy, mpmath and the existing
modules named in the source manifest. The complete fresh recovery record is
[QUALIFICATION_recovered.json](QUALIFICATION_recovered.json). The 30-check
protocol also exercises a common-scale search that requires four trials,
ending at alpha=0.125. See the recovery record below for the earlier executions.

| Synthetic case | Actual squared loss before → after | Decision |
| --- | --- | --- |
| Six supervised times | 0.0218984088 → 0.000591249165 | accept |
| Terminal-only target | 0.0057819761 → 0.000156111276 | accept |
| Joint reachability backtracking | 0.1887088357 → 0.144480202350 | accept |
| Features recomputed from actual state | 0.0218984088 → 0.000591249165 | accept |
| Reused baseline state features | 0.0218984088 → 0.024012106454 | reject |

The accepted complete free trajectories match their planned states within
`6.7e-12`; their retained 12-step trajectories have zero observed drift.
The stale-feature case has teacher-forced loss `0.000591249165` and anchor
error about `3.25e-12`, yet its actual free loss increases. Admission rejects
it without changing the editor state. Another negative case uses two identical
feature rows and a terminal-only goal: the plan is physically reachable but
requires two controls differing by about `0.8919`, so shared fitting rejects.
A changed feature callable is also rejected before proposal.

Goals are fixed numeric arrays, not outputs of hidden teacher weights. The
feasible fixtures use six-dimensional one-hot time inputs, supplying six
independent design directions for T=6. The shared affine controls contain 14
parameters; the two bias parameters stay fixed under the zero-input retention
constraint. This verifies conditional realizability, not universal fitting
with fixed low-dimensional inputs or an unbounded horizon. The recurrent fixture scales
those inputs by `exp(32*tanh(x+0.2))`. These are finite-capacity functional
checks, with zero real-data examples or learned representation claims.

The partial work ledger counts 272 actual cell calls, 3,211 implicit root
equation evaluations and zero cell VJPs across the complete qualification.
Inverse geometry, linear algebra, feature arithmetic, failed target trials,
source checks and I/O incur additional work. This is not a training-time
comparison. Long horizons, deep networks, learned heads/features and
multimodal pretraining remain outside the result.

## Recovery record

The volatile executor lost its checkout after successful 24-check and
30-check executions had been observed. Their reported counts were respectively
218 cell calls / 2,572 implicit root evaluations and 272 / 3,211, both with zero
cell VJPs. Their complete local JSON files were lost; this directory preserves
these observed summaries and does not reconstruct the original receipts.
A further execution after adding the three capacity metadata fields was
launched before the connection failed, and its completion remains unknown.
The source files were restored from previously submitted tool contents into
a persistent checkout. The recovered qualification is a new execution with
its own timestamp, environment and complete source identities.
