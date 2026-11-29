# Bounded gradient baseline core for the frozen confirmation design

This addition implements only the Q147 gradient procedure specified before any
new confirmation worlds in PROTOCOL_DESIGN.json. It does not run a real parent,
draw entropy, select a new world, or change a frozen candidate.

The original soft_value.Forest is loaded from the exact original source digest.
It computes complete finite-DAG soft-policy utility and its analytic readout
gradient. This is a gradient baseline even though it uses no neural autograd.
The wrapper zeros the Belief row BEFORE computing the gradient norm and applies
the original rate, inward projection, temperature, penalty, and earliest-best
soft-objective rule. The retained row is restored byte for byte after projection.

The timer contract starts before real input reading and Forest construction.
Only the first 75% of the already frozen whole-parent CPU allowance can be used
for iterative objective calls. A call finishing after that slice is charged
and discarded. The earlier completed incumbent survives a training deadline;
a radius, objective or source error forces KEEP. A zero Q gradient stops without
wasting the remaining update cap. The original best-soft-objective procedure
continues through nonimproving steps; it does not introduce hard-policy searches.

This core returns an incumbent, not an accepted model. The execution driver must
still serialize and reread the actual head, verify the represented exact radius,
the original GEN mean/tail gate and the TOTAL parent CPU limit including loading,
planning and final validation. Its report deliberately leaves both final gates
false. No candidate enters the confirmation cohort before those checks.

The public controls use the SHA-pinned original objective on a small explicit DAG
to compare a directional finite difference and the first masked gradient update.
They also exercise deadline accounting, discarded late calls, data-loading time,
the protected Belief bytes, zero Q gradient, earliest ties and failure KEEP.
These controls are numerical/method qualification, not evidence from the five
private checkpoints or the newly proposed worlds.

The remaining executable phases are listed in BASELINE_CORE_PROTOCOL.json.
Neither a synthetic control pass nor the later cost allowance means equal actual
CPU consumption, gradient-free editing, external-world validity, or production
admission.
