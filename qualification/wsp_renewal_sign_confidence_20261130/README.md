# Terminal direction and confidence decomposition

This is a pure kernel for the existing Renewal Bank83 diagnostic. No actual
graph, parameter, cached hidden row, or score array was read for its controls.
The actual driver is not authorized by this kernel's `source_authority: false`.
It must bind the original full Bank RESULT, score archive, action/occupancy
archive, world reports, graph bytes, source closure, and numerical profile.

## Four fixed policies

KEEP and FULL are the already saved `original_belief` and
`bank83_all_nodes` score matrices. They must have identical STOP and Q words.
SIGN copies KEEP and swaps terminal columns 4 and 5 where the two matrices'
pair winners differ. CONF copies FULL and swaps the same rows. No sigmoid,
absolute value, subtraction, posterior recomputation, or new forward defines
the new scores. Every changed word is an existing word in the same row.
The lowest-index terminal-pair orientation is 4 when both words are zero;
the actual six-action tie still chooses STOP 0 before Q 1..3 before 4..5.

SIGN has exactly KEEP's six-action policy class (0, 1, 2, 3, or {4,5});
CONF has FULL's class. This holds including zero confidence and Q ties.
With the same ordered graph, each pair therefore has identical path
probabilities, occupancy, and fees. Both actual occupancy and fee words are
checked against the saved arrays/reports. Saved KEEP/FULL are not evaluated
again. Only SIGN and CONF call the original `value_graph.evaluate`.

## Conditional theorem and its limit

One original `exact.validate` call verifies the stored finite DAG and its
nonnegative edge probabilities. Its exact rational terminal payoffs define
the true terminal winner using the original lowest-index rule. Every FULL
terminal winner must match it. A mismatch is retained, not rounded away.
Statewise terminal dominance and identical continuation actions then imply
SIGN >= KEEP and FULL >= CONF by reverse induction over the DAG. No exact
value DP is needed. This certifies the exact stored graph, not external truth
or an unrounded world. Without the alignment gate no weak-nondecrease claim
is made, even if the two observed scalar differences happen to be positive.
Confidence effects FULL-SIGN and CONF-KEEP have no guaranteed sign.

Per complete graph: two new F64 policy DPs with their two occupancies, one
exact graph validation, zero exact policy DPs, heads, hidden forwards, world
construction, gradients, or selections. A caller-owned prefix retains each
completed arm before a budget exception; this pure module is not a durable
writer. Actual source authentication and failure retention belong to the
separate once-only owner adapter. The previous FULL/reversed-FULL experiment
is historical evidence, not a newly repeated arm.

Six manufactured controls call the original source functions and cover
ties/zero/subnormal words, the two contrasts, rejected identities/edges,
wrong-bank counterexamples, and a post-first-arm budget failure. Initial
local reference materialization appended one LF and was rejected before any
control ran; exact source bytes were restored and all six controls passed.
