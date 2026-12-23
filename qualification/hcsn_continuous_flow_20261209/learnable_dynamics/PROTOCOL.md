# Continuous physical-parameter sensitivities: fixed protocol

User date 2026-12-09. This protocol is written before running the new checks.

Extend the audited moving-corridor Volterra model at commit
`c3a090dc05ece8a6c821cd9fc39fd489ec33d38b` with explicit derivatives of
drift, volatility, corridor length, initial physical point, reset physical
point, and a continuously valued positive refractory delay. The prescribed
boundary remains exactly the inherited moving boundary. This does not alter
the existing finite-volume/FIFO training model or claim its integer delay is
differentiable.

The forward reference is the unchanged inherited `moving_boundary_volterra.py`.
The new tangent solves the full renewal equation, including derivatives of all
subsequent births. It will be compared with central differences of the complete
reference forward, a reversed discrete Volterra action, physical translation
invariance where appropriate, and a separate Dirichlet eigenfunction renewal
calculation for affine walls.

Fixed cases: inherited sinusoidal boundary; inherited piecewise linear
boundary; and an affine boundary with the same offset/slope. Model defaults
remain drift=-0.5, sigma=0.5, length=1.1, initial=0.35, reset=0.55, delay=0.2,
horizon=3.0. Main step=0.01. Epsilon sequence=1e-4, 1e-5, 1e-6 for every one
of six physical parameters. Delay derivatives must also be tested at delay
0.2037, not aligned with any chosen grid. No data or labels are accessed.

For the primary moving case, three mesh widths 0.02, 0.01, 0.005 retain the
entire exit-flow derivative and cumulative lower/upper derivatives. Relative
discrepancies are reported, not called exact continuum error bounds. The
affine case also compares independent spectral forward and finite-difference
sensitivities at these widths. Upper escape remains a separate channel.

Primary checks: all outputs finite; complete-forward relative derivative
error <=1e-6 at at least one fixed epsilon for every parameter/case; full
forward baseline parity <=1e-14; forward/reverse cumulative sensitivity
agreement <=1e-10. All epsilons, including failures, are retained. No mesh,
epsilon, parameters or thresholds are tuned after seeing an outcome.
Spectral and mesh differences are diagnostics without a fabricated pass gate.

Negative control: omit derivatives of the birth measure while retaining the
explicit reset-kernel derivative. Preserve its discrepancy against the full
tangent. The continuous-delay formula must never differentiate round(delay/dt).

Run the meaningful qualification through HeptaRuntime Colab/Kaggle when
available. Local checks before then are limited to syntax/import and proof
review. Record source identities, actual runtime, all attempts and the physical
domain. This qualifies derivatives of an approximate integral solver; the
continuum statement is a separate analytic argument. It establishes no task
accuracy or training speed advantage.
