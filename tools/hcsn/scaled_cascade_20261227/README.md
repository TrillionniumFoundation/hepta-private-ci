# Layer-scaled finite HCSN cascade

This separate module uses the frozen moving-contraction and moving-network
implementations. For a finite feedforward cascade of already contractive
cells it replaces the small interlayer row-sum condition with positive layer
weights in an analysis norm. It changes neither the actual forward map nor
the existing oscillatory model.

The bound always reports both its contraction factor and the condition
number converting back to the original maximum cell norm. Large couplings
or depth can make the latter enormous. The stored qualification includes
actual transient growth in the original norm while the weighted norm
contracts. This is a mathematical and numerical sensitivity result, not a
task-quality or training-speed comparison.

## Use

From this directory, or after adding it to `sys.path`:

```python
from scaled import validate_configuration, run_validated, vjp_validated

bound = validate_configuration(network, parameters)
sequence = run_validated(network, parameters, bound, initial, inputs)
bars = vjp_validated(network, sequence, bound, terminal=terminal_seed)
print(bound.factor, bound.condition, bound.weights)
```

`network` must be the frozen finite `MovingNetwork` with its old-state clock
and a direct-target phase that passes the inherited cell conditions. The
unchanged default oscillatory phase is not such a profile; the existing
stable encoder example uses `risk_weight=1.0`. Revalidate after changing
weights or the clock. The returned immutable record binds the loaded source,
network signature and actual parameter signature.

`eta` optionally chooses a rational value in `(0, 1-cell_factor)`. Supplied
`weights` must be positive and pass the exact ratio inequalities. The default
uses `(1-cell_factor)/2` and constructs a weight per layer. Numeric use rejects
weights, reciprocal weights, or norm condition numbers outside binary64
range. `state_norm(..., dual=True)` implements the sum of weighted cell dual
norms required for a state VJP; it is not the primal maximum norm.

## Reproduce

From the repository root:

```bash
PYTHONDONTWRITEBYTECODE=1 python3 tools/hcsn/scaled_cascade_20261227/qualify.py \
  --out tools/hcsn/scaled_cascade_20261227/results/new_run
```

Choose a new output directory. Dependencies are NumPy, SciPy and mpmath,
as used by the frozen modules. The small CPU qualification uses four layers,
one cell per layer, a 64-step paired rollout, actual saved-step Jacobians,
and a separate 12-step directional finite-difference check of initial-state,
input and parameter VJPs. It exercises changed clocks/parameters, unsupported
topology classes, insufficient scaling, and unrepresentable norm weights.
The returned dictionary and `QUALIFICATION.json` include the exact rational
weights, factors, condition number, source identities, check results and
numerical limits. `TRAJECTORIES.npz` retains the underlying numerical data.

There are no real dataset examples, fitted parameters, BP training runs or
hidden teacher weights. Initial-state sensitivity bounds do not eliminate
vanishing gradients or bound arbitrary parameter gradients. Feedback,
changing norm weights during a rollout and infinite-depth limits are outside
the proved scope. See [THEORY.md](THEORY.md) for the assumptions and proof.
