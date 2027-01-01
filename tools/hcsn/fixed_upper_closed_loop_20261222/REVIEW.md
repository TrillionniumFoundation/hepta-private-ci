# Independent review of the coupled fixed-H temporal graph

Date: 2026-12-22. Reviewed sources and executed interface checks are pinned
in [INTERFACE_REVIEW.json](INTERFACE_REVIEW.json). The single-cell law,
geometry, queue clock and local reverse are derived in
[THEORY.md](../fixed_upper_temporal_20261222/THEORY.md).

## The implemented graph

Each controller state is `s_i=sum_j y_j*active_ij`, where
`y_j=(j+1/2)/N`. It is an unconditional active first moment in normalized
coordinates, not a conditional or physical mean. All controllers read the
same old population state. The coupled equilibrium returns a target
boundary; the actual boundary relaxes toward it before the population
step's new-frame reset. Output Call/Risk observations use the actual
post-step boundary, active masses and refractory clock.

The controller's Call/Risk/margin fields are evaluated at an encoded point
and the target boundary. The actual population Call/Risk observations form
outputs; the explicit feedback summary is the active first moment. Direct
feedback of those population observations would define another variant.
The event output is absorbed mass per step, not a rate before division by dt.

## Reverse-chain audit

The reverse adds post-step observation cotangents, applies the ALE/FIFO law
pullback, sends all target-boundary cotangents to the simultaneous implicit
controller VJP, and then adds `y_j*bar_s_i` to old active masses. There is no
extra boundary term for this fixed-y summary. Input and parameter cotangents
are accumulated once per time step; feedback uses the same old states as
forward. Initial-state cotangents are returned explicitly.

For raw couplings, `W=cap*tanh(raw_coupling)` is differentiated with
`cap*(1-tanh(raw_coupling)^2)`. The cap allocates the row contraction budget
equally over three field messages and all cells: `4*.5/(3*n*Delta_i*L_alpha,j)`.
For exact valid derivative bounds this keeps the cost equilibrium's bound
at most `.5`, below the numerical admission threshold `.8`. The executable
uses 1%-inflated floating endpoint bounds, not interval enclosures. This
bound does not establish contraction of the whole temporal network.

No missing term was found in this declared graph's reverse. Numerical
whole-graph qualification remains separate from this source review.

## Initialization and mathematical scope

Default initial boundaries invert the midpoint of each fixed cost box;
active populations use the cubic reset deposit and refractory mass is zero.
The initializer is fixed, not an additional trainable parameter block.
An owner learning initialization must chain the returned initial cotangents
through its own initializer, including the reset-deposit derivative.
Coordinate checks with positive initial masses use the defined finite-measure
extension; probability-preserving perturbations are its zero-total-mass
tangent directions.

At fixed mesh, clock and finite horizon, the exact-real admitted graph is
C1 by composition of the C1 equilibrium and differentiable temporal maps.
Its Jacobian is bounded on compact admissible parameter/input sets. This
does not differentiate Picard/Brent stopping branches or a continuum PDE,
and the bound is not uniform in horizon or grid refinement. Retained-primal
work is linear in sequence length for fixed sizes, with scalar inverses,
banded population solves and coupled adjoint solves still paid each step.

## Executed interface and domain checks

The independent run used 3 cells, 16 active bins, 4 refractory slots,
dt=.025, relaxation=5, five input coordinates and two time steps. It used
one forward and two VJPs, without fitting or training.

| Probe | Observed result |
| --- | --- |
| Replace a retained parameter mapping entry | TypeError |
| Assign a retained parameter array element | ValueError |
| Mutate caller input/parameter arrays after forward | Retained copies unchanged |
| Reverse with relaxation 6 | Rejected before reverse |
| Construct 8 active bins with the whole default cost box | Rejected by endpoint support check |
| Reverse using another instance of the same configuration | Accepted; all returned cotangents identical |

The review identified missing configuration binding and a mutable retained
parameter dictionary; these were repaired before the recorded final checks.
Step and Observation carry operator signatures, Sequence checks the complete
configuration, and retained parameter entries use a read-only mapping. These
guard ordinary API misuse, not arbitrary tampering with Python objects.

For default physics and the entire cost box [.05,.8], endpoint boundaries
are approximately -.0478014330 and -.8441830154. Reset indices are
1.705373105 and 5.940150193, inside (1,14). Monotonicity covers all intermediate
targets and their relaxed convex combinations. All six cell/endpoint cases
were checked. Construction now checks both endpoints for other configurations
instead of inferring full-domain validity from the midpoint initializer.

The reviewed model differs from the historical fixed-L eight-cell network.
This review does not establish checkpoint equivalence, training quality,
architecture superiority, continuum-gradient convergence or native HIA
execution. Those require their own completed experiments and interfaces.
