# Coupled boundary-only QVI layer qualification

Written before execution. This layer holds a complete **current physical
active/age law** per cell fixed, and solves simultaneously for cost logits,
local QVI boundaries and local value observations. It does not evolve the law,
move a physical wall, or claim an optimal policy for the coupled system.

Use four heterogeneous Brownian contracts, each with strictly positive delay,
six physical active nodes and three refractory remaining-time nodes. Three
external-drive cases and two complete laws give six coupled cases. The cyclic
boundary matrix deliberately has a sufficient unweighted row bound above one,
while the nonnegative derivative matrix admits a positive weighted norm with
contraction below one.

The independent oracle uses a scalar numerical boundary root (no Lambert W),
linear-reward killed potentials, and genuine first-hit renewal for both C and
smooth R. Its vector root does not use the candidate implementation or its
derivatives. Ten parameter directions and three finite-difference steps check
drive, own-value gains, boundary links, full-law tangent vectors, and cost
floors. Adjoint cotangents include control, boundary and both own observables.

Absolute limits: `3e-10` for primals and `3e-6` for scalar adjoint directional
derivatives. Test a separate strict 2+2 topology and its lower-to-upper cut;
upper input/adjoint influence must vanish to `3e-11`. Include a deliberately
unresolved Lipschitz matrix, rejected without asserting that it has multiple
fixed points. An active atom exactly on a moving boundary checks C1 value
sensitivities across the piecewise second derivative at several step sizes.

The result records analytic domain bounds, actual residuals, all directions,
all finite-difference steps and source hashes. The script refuses to overwrite
`RESULTS.json`. This protocol measures no task accuracy or training speed.
