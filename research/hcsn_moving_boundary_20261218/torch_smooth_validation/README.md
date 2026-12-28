# Batched Torch smooth stopping-risk qualification

`TorchSmoothRiskChannel` keeps the complete path normalization in autograd:

```python
from torch_smooth_risk import TorchSmoothRiskChannel

layer = TorchSmoothRiskChannel(
    times, discount=0.7, nodes=192, time_nodes=32, cutoff=4.0
)
p = layer(boundary, initial, drift, sigma)
details = layer.evaluate(boundary, initial, drift, sigma)
normalization = layer.normalization(boundary, drift, sigma)
```

Boundary shape is `(..., number_of_knots)`; the other inputs broadcast with its
batch shape. Initial and boundary use absolute log coordinates. Boundary must
be FP64 on the module's device. The executed qualification is CPU/FP64; GPU,
HIA and training-performance benefits are not established by this directory.

The differentiable quantities are every boundary knot, absolute initial
state, constant drift and constant positive diffusion. Time knots, discount
and numerical profile are fixed configuration. Differentiable time/discount
tensors are explicitly rejected. A non-differentiable scalar discount tensor
is converted to a Python scalar before constructing fixed time weights.

## Normalization and contact semantics

The code propagates the positive entrance density and computes
`A=A_T`, `C=integral exp(-q*t)*(A_t-A_T) dt`, `B=A+q*C`, `k=A/B`.
The first interval uses `t=u^2`; later time intervals use ordinary positive
Gauss weights. The value is `P=F+A*(F-G)/(q*C)`, with a separate algebraic check
against `(F-k*G)/(1-k)`. No coefficient is detached or frozen across inputs.

For `initial <= boundary[0]`, P/F/G equal one and the value derivatives are
zero, including the selected branch at contact. Future dynamics for those
rows are skipped. Their normalization fields are zero sentinels with
`evaluated=False`; these entries are not physical normalization estimates.

The exact continuous-integral C1 theorem is in the parent theory document.
Independent finite quadratures for F/G and entrance slopes need not satisfy
exact C1 at zero. Right-side value/derivative scaling and mesh refinement are
empirical checks; the stopped branch's zero gradient alone is insufficient.

The active domain requires q>0, positive diffusion, the parent FP64 arithmetic
domain, resolved entrance flux, positive C, and `1-k >= 1e-6` by default.
Quality guards do not prove accepted gradients accurate for every input.
The combination can amplify errors by its normalization condition number.
Raw sub-tolerance range residuals are retained; probabilities are never clipped.
This is a stopping-risk channel, not a proven feasible debt Put or equity Call.

## Frozen formal panel

The protocol contains five previously frozen NumPy paths and eight new paths
generated with Python `random.Random(184218)` before formal execution. It uses
192/32 and 384/64 spatial/time profiles. Six paths compare P/k/A/C gradients
for all knots, initial, drift and sigma with independent NumPy finite differences.
Both FD stencil sides and all raw gradients are retained.

Further checks cover weighted batch gradients, absolute translation, mixed
stopped/live rows, contact convergence, four independent affine full-channel
references, six affine entrance references around the asymptotic switch and
negative drift -20, and five explicitly rejected configurations. Arbitrary
endogenous boundaries and derivatives in q or knot times are outside scope.

Publish source plus protocol first, then run with that full immutable identity:

```sh
python research/hcsn_moving_boundary_20261218/qualify_torch_smooth_risk.py \
  --source-commit PUBLISHED_FULL_COMMIT \
  --output research/hcsn_moving_boundary_20261218/torch_smooth_validation/run_v2
```

The runner refuses an existing directory, saves cases before its final
summary, records source hashes before and after, and preserves all failed
attempts. The supplied commit is an explicit provenance argument; an independent
review must bind the file hashes to the published Git objects. Development
unit-test receipts are separate from this formal qualification.

## Retained interrupted first attempt

`run_v1/process_failure.json` records exit 137 after ten complete case records;
all ten passed their recorded checks, but the remaining cases and references
were incomplete. The full attempt is not counted as passed. Exit 137 alone
does not establish an OOM event or a numerical error.

Inspection identified graph-connected normalization tensors retained across
cases by the first runner. Execution revision 2 recomputes each scalar VJP
with `retain_graph=False` and immediately materializes diagnostics as ordinary
numbers. It preserves every original case, grid, threshold and mathematical
module. `runner_memory_fix_check.json` compares one retained case with the new
execution strategy. Formal qualification and independent probes run in order;
their diagnostic wall times are not performance comparisons.
