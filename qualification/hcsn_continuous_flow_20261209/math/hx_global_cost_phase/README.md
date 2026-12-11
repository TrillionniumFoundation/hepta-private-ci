# Scalar global HX cost phase reference

This create-only directory implements the fixed-financial, stationary positive
cost family with a finite threshold and a genuine no-intervention phase.
The full financial HX cash flow is retained. Read `PROTOCOL.md` for the finite
numerical scope, exact input semantics and predeclared qualification.

## Input and messages

The independent input is ell=log(K/Kmax). It preserves a distance to the phase
which can be lost by first rounding raw K to Kmax. The stable distance is
-Kmax*expm1(ell). The reference does not reconstruct information discarded by
an external raw-cost representation.

The outputs are physical boundary B, B squared, value excess U-F, original
discounted count N, explicitly transformed risk message N cubed, and fixed-time
renewal firing density. First ell derivatives are analytic in the candidate.
Negative-side formulas avoid the exploding homogeneous mode, and logs retain
information when binary64 outputs naturally underflow.

The raw boundary is not C1 at the phase. Raw risk is also not C1 when gamma
is at most one. Their phase derivatives are explicitly undefined with
one-sided traces; B squared, U-F, N cubed and finite-time flow have zero
composite derivatives at the transition. These statements are not assigned
to an arbitrary time-varying population.

## Reproduce

Use Python 3.12, NumPy 2.3.5, SciPy 1.17.0 and mpmath 1.3.0. No Torch or
remote accelerator is required. In the complete math-root layout:

```bash
python hx_global_cost_phase/qualify.py --expected-manifest-sha MANIFEST_SHA256 --out hx_global_cost_phase/reproduction_local.json
```

Replace the placeholder with the SHA-256 of the reviewed frozen source
manifest. The qualifier verifies its identity and all dependencies before
candidate import. It never overwrites an existing result or summary.

The fixed roster contains 60 scalar cases, three exact binary root exponents
gamma=.5,1,2, and three fixed firing times per case. It includes very small
costs, both sides of the matched threshold, extremely close active points and
the phase/inactive side. The independent oracle reconstructs the original
full HX model at 80 digits. Both ordinary value gates and log/representability
gates are required; a small absolute number cannot hide a derivative lost by
premature underflow.

The first result must retain every failure, underflow, below-floor relative
error, root diagnostic and negative control. Large raw results belong in the
private evidence bundle; the source directory may carry a compact summary.

## Scope

This is a scalar numerical reference, not a training result. It freezes
financial parameters, reset, delay and observation while differentiating cost.
It does not extend the already-qualified local Torch network to the global
phase, claim a uniform extreme-parameter floating error bound, implement
physical-parameter derivatives, or demonstrate a model-quality or speed
advantage.

