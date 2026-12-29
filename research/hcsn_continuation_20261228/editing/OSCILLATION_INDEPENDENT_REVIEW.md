# Independent review of the autonomous orbit continuation

This review read `orbit.py`, `THEORY.md`, `PROTOCOL.md` and `qualify.py` before
the prescribed run, then checked the saved evidence. It ran no ODE, shooting,
phase integration, new parameter trial or model training. The implementation
and original receipts were not modified.

## Mathematical checks

No mandatory mathematical or protocol correction was found. For boundary
parameter `b`, both the initial section-chart derivative `S[0][:,b]=(1,0)`
and event derivative `h_b=-1` are included. Integrating fixed-time variations
through the intermediate downward event is consistent with the continuous
vector field and absence of a reset. The final upward event correction gives
the return derivative; `q_p=R_p/(1-R_q)` and the total period derivative then
include the periodic fixed-point displacement.

The bordered adjoint normalization, negative integral for the total period
gradient, and finite-return covector identity have consistent signs. The
qualification compares recovery-state kick derivatives with
`-event_covector[k,1]`, as required by `E_k=-grad(t_k)`. The simple unit
multiplier and nonzero section speed are explicit assumptions. A solved
floating-point shooting equation and its pointwise return multiplier do not
constitute an interval existence or uniform contraction proof.

## Saved evidence checks

The [qualification](../oscillation/results/QUALIFICATION.json) has 21 passing
checks. All eight recorded source identities and the NPZ identity matched
the current bytes. The exact recorded identities are:

- qualification SHA-256:
  `57edb08d6862248bdcd7abb870ccd2b2a1ec493a5192b33f6c7e3b5c15e1b278`
- trajectory SHA-256:
  `b89d4cce2921c35db1bbde6ffef77e821fcbba0620e051de580a05f8629a22b9`

Using only the stored `M`, `S`, terminal vector field and scalar return data,
the event correction, periodic-coordinate derivative and total-period
derivative were recomputed for all three tolerances with zero discrepancy
from the stored formulas. The initial augmented path contains the required
boundary-chart derivative. Both finite-k kick finite differences exactly
reproduce their stored values from the saved positive/negative event times.
The saved adjoint integral equals the final integral coordinates of its path.
The maximum difference between the two stored-data finite-k covector formulas
is `2.683428377281416e-7`, within the prescribed `2e-5` gate.

The upward speed is approximately `0.0243428`, event amplification `41.0799`,
return gap `0.4811713`, fixed-point amplification `2.07826`, and eighth-return
transverse factor `0.00525039`. These conditioning numbers remain part of the
result. Identical section coordinates across refinements do not prove exact
closure: the accepted shooting residual is close to its finite tolerance.

The record retains 129 IVP attempts, 225,066 reported completed-solver RHS
evaluations, 225,548 field bundles, 27 cycle-root evaluations, one bordered
linear solve and 32 physical full-return kick replays. The failed no-return
control is retained. These are API/callback counts, not FLOPs or private
SciPy event-root iterations. The result supports one conditional autonomous
cycle and its local sensitivities, not learned tasks, coupled-network
stability, hard resets, global phase coordinates or a training-speed claim.
