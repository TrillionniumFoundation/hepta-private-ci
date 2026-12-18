# Post-hoc query-dual residual refinement protocol

This is an additional development diagnostic selected after the first width-1
Q24 run exposed eight remaining refusals. Original `PROTOCOL.md`, source and
all eight original arithmetic/batch combinations remain unchanged. Other batch
widths were still finishing when this refinement was specified. Selection is
adaptive; higher certificate coverage is not new task-generalization evidence.

The proposed refinement tries only rows recorded as `-1` in the completed
original results. It reconstructs the exact live-row ridge system for each such
query from the existing stream, obtains the same Cholesky fallback candidate,
and first verifies that the original certificate still refuses it. It does not
rerun certification for every original row or relabel original outcomes.

For `R=GQ-DT`, approximate the dual solution `G^-1 x` by exact dyadics `S/E`, with
`E>0`, and compute its exact integer residual `e=G S-E x`. For a proposed action
`a` and competitor `b`, let `r=R_a-R_b`, `m=x'(Q_a-Q_b)` and `c=E m-S'r`. Then

    D E * x'(W*_a-W*_b) = c + e' G^-1 r.

Since `G>=lambda I`, strict ordering is certified if

    c>0 and c*c*lambda*lambda > (sum e_i*e_i)*(sum r_i*r_i).

Zero center with zero error bound proves a tie; first index wins. Every competing
class must pass. No floating quantity participates in this acceptance test.
The approximate dual solve is an untrusted numerical proposal: its residual is
checked exactly, so a bad approximate solve can cause refusal but not justify an
otherwise invalid certificate. The quantized candidate coefficients and their
proposed action are unchanged. A failed refinement remains unresolved.

Before the selected real-data diagnostic, validate the implementation against
independent Fraction oracles with perturbed primal and dual proposals, wrong
candidate winners, partial/full withdrawal, exact ties, quantization and both
arithmetic profiles. Preserve test refusal counts as well as accepted decisions.

Report original and refined outcomes separately for each width and arithmetic
profile, including all selected row identifiers. Record CPU/wall for exact state
reconstruction, primal fallback, original refusal reproduction, and dual-refined
certification. Include total selected-panel cost. This is not a whole-program
speedup measurement, and the first original pass's full cost is never removed.

Implementation precondition: this reference diagnostic is single threaded. The
caller must keep the state unchanged throughout dual refinement; it is not an
atomic concurrent snapshot API. Invalid/nonfinite/failed numerical proposals
remain explicit refusals with reasons and contribute to attempted/refused counts.
