# Shared Bernoulli pair: separate FP64 profile

The `paired64` candidate keeps the T2 half predictor and T3 full propagation
of `cubic64`. It changes the rate implementation for every probability arm.
For a nonnegative scalar a, the Bernoulli function satisfies

    B(a) = a / expm1(a), with B(0) = 1,
    B(-a) = B(a) + a.

Only B(abs(Pe)) is evaluated. The other direction uses the nonnegative sum
B(abs(Pe)) + abs(Pe). A sign selection assigns the two directions. This
avoids cancellation from subtracting a large negative signed Pe from a
Bernoulli value. Mesh/diffusion/force scalars are captured once per forward;
the Pe expression retains the original multiplication and division order.

Both rates remain nonnegative without clipping, including either tail. The
same global exit-rate proof, declared substep count and actual-rate checks
remain active. The reflected top edge remains exactly zero. The independent
decimal reference check includes zero, either side of the small-series/tail
thresholds, and both signs. A dense feedback grid covers all eight probability
arms and all four declared meshes against the original implementation and
global admission bound.

This identity is exact mathematically, but the rate bytes and resulting
features need not be bitwise identical to the previous implementation. It is
therefore a separately named profile with fresh development fits on the
same cached inputs, all nine arms and the same 32-head budget. No confirmation
data are consulted. Tanh retains the previous exponential midpoint update.

Any measured speedup belongs to the complete revised implementation, which
combines a different integrator and fewer exponential evaluations. It is not
evidence that cubic time discretization alone is faster. Original legacy
controls and all failed midpoint/Cayley/T4/T3 development results remain
available; a successful cost claim must still meet the frozen actual
double-work legacy budget using balanced paired measurements.
