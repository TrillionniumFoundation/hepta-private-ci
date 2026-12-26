# Remove the local ridge-coefficient quantization term after the first gradient

[The previous experiment](../direct_secant/README.md) identified the
propagated local initial-model error as the largest median secant
response error. Compare it to measurements derived entirely from two
actual root iterates and their previously transmitted remote gradients.
Keep the same direct-line schedule, byte caps, seven remote participants,
root rotations and integer loss checks. Charge no new payloads, retain
the cost of initial and previous state, and account for computation.
Use the exact same public tasks. Lock code before fitting, then model
identities before re-scoring. No estimates of new task performance.

## Construction

The first step of every variant must match the prior ridge-based
secant. There is then no previous gradient. For later updates form the
actual model difference s and estimate G s by the owner's difference
of gradient centers. Compute the two gradient packet error radii in
the prior integer units. Bound the nominal scalar curvature from below
by subtracting the sum of absolute displacements times the componentwise
combined radii. Use exact integers for every sign decision. If the
lower bound is not strictly positive substitute a zero rank term for
this owner. Never divide by an unverified sign. Use binary64 for the
accepted vector normalization, cap each magnitude by the square root
of the received Gram diagonal, and use the same positive definite
preconditioner construction and exact post-rounding loss test as before.

Primary is the difference from the initial shared anchor, retaining
one gradient per owner. Compare differences from the previous iterate,
the primary with a seeded random sign control after clipping, and the
old ridge-based secant at every round. Replay the previous training
trajectory, decisions and costs including the unchanged one-round
panels. Score every variant. Separately report the 96 one-round root
assignments and the 96 assignments that can exploit a second gradient.

## Checks

Outside the solver use local exact integer rows to check every later
gradient-difference enclosure and scalar curvature bound. Measure the
norm of the true response, the observed error, the curvature-width
ratio, how often the lower bound is insufficient and how often clipping
is necessary. Cover zero and negative nominal curvature, exact boundary
equality, a one-unit change above the bound and stale observations.
Check actual training gaps and smallest eigenvalues, held-out task-equal
Brier, absolute central distance at most .001, strict-threshold changes,
worst roots, mixed panels and all controls. Report independent training
and audit times and extra memory, including the stored anchor packets.
