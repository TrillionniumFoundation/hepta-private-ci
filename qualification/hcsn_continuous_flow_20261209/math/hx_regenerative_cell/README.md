# HX regenerative cell reference

`cell.py` consumes the complete frozen finite-maturity HX equity evaluator and
uses the same Brownian log-distance generator for repeated first passage. It
returns the policy value, discounted firing count, optional finite-time event
density/count, and their financial/reset/delay/input gradients. This is one
fixed-coefficient cell; no trained architecture or speed result is included.

From the workspace root:

```python
from hx_exact_reference import Parameters
from hx_regenerative_cell.cell import evaluate_cell

cell = evaluate_cell(
    Parameters(),
    log_margin=0.05,
    reset_gap=0.15,
    refractory_delay=0.2,
    cost_mode="matched",
    times=[0.0, 0.2, 0.51, 1.2],
    direction={"r": 0.001, "reset_gap": 0.002, "input": 0.001},
)
```

Exactly one of `log_margin` and `physical_value` is required. Fixed physical V
retains the high-precision moving financial boundary chain from v4; the initial
log distance must remain strictly positive. Reset is specified as an independent
log gap. Scalar outputs contain `value`, `parameter_gradient`, `input_derivative`
and, when requested, `jvp`. Activity uses the same fields with lists in the
shape of the supplied observation times. Times are held fixed in the gradients.

`free_boundary` is a differentiable output, including all nine financial
sensitivities and its JVP. `physical_safety_margin` uses stable `b*expm1(x)`
with the full coordinate chain. At fixed financial parameters the boundary b
has no initial-input dependence: passing only b would discard the input. A
margin or activity output retains it. Conditioning financial parameters on
inputs is a further architecture choice, not a coupled network implemented here.

`cost_mode="matched"` derives `K=exp(-r*tau)*E(a)` and differentiates this
constraint, so `U=E` and the original smooth fit survives. Independent mode
requires `intervention_cost=...`; it supplies a separate K derivative, including
`U_K=-N_r`, but generally changes the boundary value and slope. The API omits K
from the matched mode's independent parameter list. A direction containing an
independent K component in matched mode is rejected.

In the matched family, `U=E` also implies `U_a=U_tau=0` at fixed initial x or V.
A loss observing only this value cannot identify reset gap or refractory time.
The firing-count/activity channels carry their separate sensitivities; they
must be observed or used by the model if these parameters are to be learned.
An analytic derivative does not, by itself, guarantee parameter identifiability.

`financial_domain` records failed necessary checks and negative values. Passing
the checks at a few points still has status `not_certified`; positive roots
never promote the candidate to an optimal policy. A negative matching payment
is reported as a subsidy, without silently clipping it to zero.

`PROTOCOL.md` fixes the exact qualification roster and gates before execution.
`qualify.py` verifies `SOURCE_MANIFEST.json`, writes a create-only result, and
returns a nonzero process status if its declared gates fail:

```bash
python hx_regenerative_cell/qualify.py \
  --expected-manifest-sha THE_FROZEN_MANIFEST_SHA \
  --out hx_regenerative_cell/result.json
```

The parent schedules this qualification outside the paired CE timing window.
No qualification has been executed merely by writing these source files.
