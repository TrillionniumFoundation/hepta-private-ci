# Moving HCSN: a validated contractive encoder profile

This extends the existing continuous free-boundary network with a constrained
stable encoder mode. The original oscillatory mode is retained unchanged.
[THEORY.md](THEORY.md) proves the conditional bounds; [contraction.py](contraction.py)
implements global field bounds, exact rational matrix checks, a trainable row
parameterization, and configuration-bound execution.

The actual nonlinear Jacobian is checked, including four independently varying
RK4 stage slopes. A stable linear decomposition or bounded individual states
do not establish this stronger property.

## Use

With this directory on Python's module path:

```python
from contraction import DirectTargetPhase, validate_configuration, run_validated
from network import MovingNetwork

network = MovingNetwork(phase=DirectTargetPhase(risk_weight=1.0))
# parameters has the existing U, V, bias, offset layout. Use bounded_rows
# on U and V, or provide weights that satisfy the checked coupling budget.
receipt = validate_configuration(network, parameters)
sequence = run_validated(network, parameters, receipt, initial_states, inputs)
```

Revalidate after updating weights or physical configuration. A stale receipt,
the original oscillatory configuration, an excessive coupling budget, and the
large unstable RK4 clock are rejected. Signatures are ordinary consistency
checks, using the existing network implementation; this interface introduces
no security claim about deliberately forged Python objects.

## Reproduce

```bash
PYTHONDONTWRITEBYTECODE=1 python3 tools/hcsn/moving_contraction_20261227/qualify.py --out /tmp/hcsn-contraction-new
```

The destination must not exist. `qualify(Path(...))` also returns the complete
JSON-compatible result for a connected execution runner. Dependencies are
NumPy, SciPy, mpmath, and the existing fixed-upper, moving-phase, geometry,
direct-target and network Python files listed in the output source identities.
No dataset or fitted model is required.

## Measured qualification

The local mathematical qualification completes in about two seconds on the
current CPU environment. It is a correctness exercise, not a speed benchmark.
It retains the full JSON report and 128-step cell / 64-step network traces.

| Quantity | Result |
| --- | ---: |
| Qualified continuous contraction rate | 0.02 per model-time unit |
| Qualified RK4 substep factor | 0.999 |
| Qualified complete cell macrostep factor | 0.998001 |
| Qualified two-layer constrained network factor | 0.9993540086 |
| Largest measured paired cell-step ratio | 0.9964321796 |
| Largest measured full cell-Jacobian norm bound | 0.9966964731 |
| 128-step initial-state Jacobian norm bound | 0.1994466925 |
| Corresponding theoretical bound | 0.7740428189 |
| Analytic reverse versus composed Jacobians | 9.72e-17 |
| 128-step finite-difference derivative discrepancy | 3.01e-10 |

The exact numerical configuration is the existing default with `risk_weight=1`.
The metric `[[.1,-.06],[-.06,1]]` was chosen during exploration, then verified
over the full declared slope interval. The JSON keeps the two endpoint LMIs,
all 16 RK4 vertex inequalities, exact rational minors, and auxiliary bounds.
Field upper bounds agree after independently evaluating at 80 and 120 digits.

Two negative controls are essential. The original regenerative weight has an
equilibrium with real eigenvalue part `+0.0007106073`. For the stable continuous
profile, `dt=12, substeps=2` produces a macrostep multiplier `3.1052187849`,
although the old linear-decomposition radius is only `0.5785834080`. An
independent interval evaluation confirms both witnesses. The old boundedness
check is operating within its documented scope; the new contraction check
addresses a stronger property.

The first local result used the `digits` metadata key for the maximum interval
precision. The final qualifier names the checked precisions explicitly. The
mathematical calculations and negative controls are unchanged.

## What this establishes

The stable subclass controls differences and initial-state adjoints for all
drives and admissible boundaries under the stated clock and weight constraints.
It admits input-driven transient threshold responses, but strict contraction
excludes nonconstant autonomous limit cycles. Oscillatory spiking therefore
remains a separate mode. This package establishes neither a task-quality gain
nor faster pretraining, and it does not solve unknown internal-target learning.
Interval arithmetic is part of the numerical trusted base; the binary64
trajectory/VJP evidence is separate from the real-map inequalities.
