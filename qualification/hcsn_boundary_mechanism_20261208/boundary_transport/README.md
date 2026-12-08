# Boundary interface qualification

This addition addresses the moving-boundary interface left open by
`qualification/hcsn_rollover_audit_20261206/theory/FINITE_FLOW_GRAD.md` on
`research/hcsn-rollover-continuation-20261207-37ba` at
`bd31fb9d98cefd22d77af819d6af3b0e22f7334a`.

`BOUNDARY_TRANSPORT.md` proves an exact pushforward of the complete active
and refractory state between two constant-coefficient input blocks. An upward
boundary jump converts swept active mass into a new age-zero refractory
cohort. A fixed absolute reset point implies that the reset margin changes
with the boundary. The note derives the missing Leibniz term, its cancellation
for compatible positive-time total-event observables, and the full weak tangent
in the incoming state and boundary shift.

The implementation is a CPU SciPy reference that integrates a caller-supplied
full density and retains active and refractory atoms. It provides the interface
shift derivative; it refuses a classical derivative exactly at an active-atom
crossing. Its `transport` result contains the **new** refractory age-zero atom;
the caller must append it to the unchanged incoming refractory age measure.
The integrated `expected_count` path includes that existing measure explicitly.

At zero shift, an incoming density with nonzero boundary trace has no
instantaneous absorbed-mass derivative; the transport flags this separately
from the compatible positive-time event count. Nonfinite or unrepresentable
parameters and sums beyond the declared 100,000-term reference budget fail
explicitly.

Reproduce with:

```sh
python qualification/hcsn_boundary_mechanism_20261208/boundary_transport/validate_boundary_transport.py
```

The controlled density-and-atoms witness checks probability conservation,
absorbed mass, analytical boundary gradients against finite differences, and
the non-smooth atomic case. Four additional 200,000-trajectory checks sample
exact inverse-Gaussian inter-event times, independently verifying count and
reset semantics without time stepping. Raw observations and source hashes
accompany the code. This work does not implement a continuously moving-boundary solver,
a finite-moment closure, an accelerator kernel, or a trained-model benchmark.
