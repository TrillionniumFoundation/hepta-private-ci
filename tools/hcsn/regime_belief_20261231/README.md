# Directly authored regime transport

This candidate adds hypothesis redraw to the existing 12-hypothesis numeric
belief cell. All 168 original F32 words remain byte-identical. It adds 12 unit
redraw weights and one `rho = 1/128` word: 181 F32 words, or 724 raw bytes.
There is one fixed candidate, no parameter sweep, no gradient fitting and no
GPU training. Observation posterior updates are inference state, not edits.

The new transition is `D[k,j] = (1-rho) I[k=j] + rho pi[k]`, with `pi` obtained
by normalizing the stored redraw weights. It preserves the latent sign during
redraw and then applies the chosen hypothesis's sign dynamics. The first
observation skips both transitions. The reset probability is per observation
interval, not a physical-time rate or a first-passage reset.

The model API provides `initial`, `step`, `outputs`, `forecast_plus`, `dumps`,
`loads`, `checkpoint`, `restore`, `identity` and `parent`. The bank's immutable
arrays are available through `model.bank`; `model.arrays()` adds the redraw
weights and reset scalar. Complete state is still a `(K,2)` F64 log posterior.
The model/runtime identities reject cross-version relabeling. Owner epochs,
transactional adoption and rollback belong to the persistent-cell layer.

Run the meaningful arithmetic and lifecycle checks from the repository root:

```bash
python -B -m unittest tools.hcsn.regime_belief_20261231.test_regime -v
```

Freeze the candidate in a new directory before evaluating new task seeds:

```bash
python -B -m tools.hcsn.regime_belief_20261231.freeze --output /tmp/regime-frozen-run01
```

The freeze writes actual zero-reset control and candidate NPZs, exact source
and weight identities, and the parameter-choice rationale. It does not run a
task panel or assert a task-score benefit. Load those exact artifacts in the
independent evaluator; do not reconstruct a candidate from later defaults.

[Mathematics and scope](MATHEMATICS_ZH.md) derives the recurrence, a posterior
mass recovery bound and a finite-path observation log-loss bound. These are
not hidden-state accuracy guarantees. The separate
[HIA Q30 implementation](../regime_belief_native_20261231/README.md) now has its
own finite native qualification; this F64 log-state implementation keeps its
original identity. The old 168-word bank's provenance does not qualify the new
whole-model execution. Actual task effectiveness and retention remain
independent evaluation results.
