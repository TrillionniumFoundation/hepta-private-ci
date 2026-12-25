# Cell composition qualification: fixed synthetic protocol

This is a new, standalone mathematical and executable probe. It neither changes
the Hepta production runtime nor executes a foundation model. Its purpose is to
identify two concrete obligations missing from a shape-only Cell interface:
semantic alignment outside its calibration span, and stability after a local edit
is inserted into a recurrent graph. Existing native ridge, HCSN communication,
and protected-readout results remain prior work and are not counted again.

## A. Port composition

Use dimension eight and all 256 Rademacher inputs as a fixed exhaustive panel.
The target receiver computes x[6] + 2*x[7]. Three sender Cells emit distinct
signed permutations of the same eight-dimensional signal. For anchor ranks
2, 4, 6, 7 and 8, calibrate the exact minimum-norm linear adapter on the first
r coordinate basis vectors only. All arithmetic is integer or rational.

Report full receiver MSE and exact predictions for the exhaustive panel. Compare
unaligned copying, calibrated adapters and a task-declared two-coordinate port.
The last port is explicitly programmed from the known task semantics; it is not
learned autonomously and must not be called an emergent capability. Message
counts use payload int32 bytes only; no WAN/codec cost is inferred.

Also construct two destination semantics that agree on all seven anchors and
disagree on the eighth direction. Verify equality on every anchor and disagreement
on the full panel. A profile check must reject stale encoder, different feature
order, generation, or physical unit, independently of equal vector dimensions.

## B. Recurrent composition

Use the exact linear two-Cell law h'[0]=h[0]/4+b*h[1]+u[0],
h'[1]=h[1]/4+b*h[0]+u[1]. A local teacher on fixed inputs requires b=1.
Compare b=1/4 (baseline), b=1 (unconstrained exact local fit), and b=1/2
(explicit graph-constrained candidate). Individual internal poles remain 1/4.

Check weighted nonnegative gain envelopes with a strictly positive rational
vector v and q=max_i (Gv)[i]/v[i] < 1. For accepted graphs, verify a declared
uniform additive disturbance bound eta/(1-q), and compare exact trajectories
with frozen synchronous and alternating asynchronous schedules at delays 0,1,2.
This is a sufficient condition for the specified gain model; rejection does not
prove every nonlinear circuit unstable. Here the unguarded linear example has an
actual eigenvalue 5/4, so its instability is independently established.

Use 80 ticks and one nonzero initial signal. No hyperparameter or checkpoint
selection uses the output panel. Record all outputs including failures of the
unconstrained circuit, exact source SHA256, elapsed execution time and zero BP
calls. Program construction and audit time are not measured as training time.

This probe closes executable formulation/reproduction of these two checks only.
It does not close real cross-model alignment, learned topology selection, source
authorization, adversarial execution, independent utility, or PoUW.
