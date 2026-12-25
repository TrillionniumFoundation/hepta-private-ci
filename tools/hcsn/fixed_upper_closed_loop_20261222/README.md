# Fixed-H closed-loop population network

This stage connects the [coupled equilibrium controller](../fixed_upper_cost_20261222/COUPLED_BOUNDARY.md)
to the [moving-boundary population step](../fixed_upper_temporal_20261222/THEORY.md).
It implements finite-horizon forward and analytic reverse through boundary
relaxation, probability transport, absorption, refractory aging, reset
geometry and post-step Call/Risk observations.

## Model and derivative contract

Each cell stores its actual boundary, active bin masses and FIFO refractory
masses. The controller reads the **unconditional dimensionless active first
moment** `s_i = dot(y, active_i)`. It does not divide by active mass. Its
cotangent enters old active masses through `y`, without an extra physical
boundary term for this particular statistic.

Each step solves `K=T(K;s,u)`, inverts compatible cost for a target boundary,
relaxes the actual boundary toward that target, and advances the ALE population
law. Observations use the actual post-step boundary and remaining FIFO clocks.
The actual boundary is a moving state, not the instantaneous optimum for the
target cost.

Controller Call/Risk/margin fields are evaluated at its encoded input and
target boundary. Population Call/Risk expectations are this version's outputs;
they do not directly replace the controller's first-moment feedback.

All physical coefficients, grid sizes, clocks and reset positions are fixed.
Learned parameters are `E`, `U`, `V`, `bias`, `xi` and `raw_coupling`.
Actual coupling is `cap*tanh(raw_coupling)`, retaining the controller's proved
gain budget. The constructor checks reset support at both cost-box endpoints;
monotonicity covers their convex hull and every relaxed actual boundary.

The qualified configuration has three cells, five input features and **72
controller parameters**. Its 16 active bins, four refractory bins and one
boundary per cell form **63 stored state scalars**. Initialization is fixed
independently of learned parameters. A downstream readout is separate.

The reverse passes observation seeds through the population adjoint, target
boundaries and controller implicit adjoint, then adds first-moment feedback
to old active masses. Raw coupling receives the exact tanh derivative.
Observation, event and terminal-state seeds are independently supported.
Returned gradients include all parameters, every input and the initial state.

Sequence records bind the operator configuration. Parameter arrays are copied
and read-only, as is their mapping. Gradients describe the specified finite
step and mathematical equilibrium, not floating-point solver branches or an
exact solution of the continuous PDE.

## Executed qualification

[LOCAL_QUALIFICATION.json](LOCAL_QUALIFICATION.json) retains all coordinate
comparisons and source identities. Nine steps and nonzero initial refractory
mass exercise release and later events.

| Check | Result |
| --- | ---: |
| Parameter coordinates | 72 |
| Input coordinates | 45 |
| Initial-state coordinates | 63 |
| Total central-difference comparisons | 180 |
| Maximum scaled gradient error | 3.43515e-11 |
| Independently executed forward sequences | 361 |
| Scalar inverse calls | 64,980 |
| Population forward linear solves | 9,747 |

The independent [REVIEW.md](REVIEW.md) and [INTERFACE_REVIEW.json](INTERFACE_REVIEW.json)
cover the chain rule, reset support and snapshot interface. Temporal-module
evidence separately covers mass conservation, repeated renewal, exact discrete
stationary identities and physical-time/grid refinement.

```bash
python tools/hcsn/fixed_upper_closed_loop_20261222/qualify.py \
  --output /tmp/hcsn-closed-loop-qualification.json
```

Use a fresh output path; the command refuses overwrite. This qualification
does not train or access development labels. Real training/readout comparison
is governed by the separately sealed
[pilot protocol](../fixed_upper_pilot_20261222/PROTOCOL.json); its outcomes must
come from actual execution results.
