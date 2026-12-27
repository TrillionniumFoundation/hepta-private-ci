# Task-supervised local targets for the moving-boundary cell

This extension uses the existing `MovingImplicit` dynamics and margin/Risk
inverse. Its new component chooses an internal target from an external
squared-error task. Its scope is one step, one cell and a fixed affine task
head; an arbitrary deep network's credit assignment is a separate problem.

Let row features be `Z=(margin,Risk)`, let the fixed task head be `Yhat=ZA+c`,
and let `Y` be the external target. Define `R=Y-Yhat`. The least-norm solution
`D=R A^+` minimizes `||DA-R||_F`, using a singular-value decomposition and no
cell derivative. Set `P=DA` and `E=R-P`. In exact arithmetic, `<E,P>=0`.
For `0<alpha<=1`,

\[
\|Y-[(Z+\alpha D)A+c]\|_F^2
=\|R\|_F^2-\alpha(2-\alpha)\|P\|_F^2.
\]

For nonzero `P`, this strictly improves the declared loss at the proposed
internal point. With deficient row rank, `E` is an unavoidable output
residual for this fixed head. Exact mode rejects an incompatible target;
projected mode reports that residual. A constant head is rejected.

The planner caps each row's displacement by `pair_radius`, then halves a
common step until every pair lies in the strict one-step reachable image.
The old states and starting pairs must come from the current forward pass.
The existing `prepare_targets` supplies inverse geometry, required drive and
finite boundary logit. Starting pairs must pass the same reachability check.
At an interior point, continuity gives a positive feasible step in real
arithmetic; a finite trial budget and binary64 may still reject it.

## From targets to accepted weights

The identity above does not guarantee a realizable parameter update. Controls
may conflict with input features, exact retention or a weight trust radius.
The integrated editor fits controls in its allowed subspace, preserves old
control maps on declared features and history, and runs original and candidate
models from actual states, rebuilding state-dependent features. It accepts
only a measured task decrease and acceptable retained outputs under matching
parameter, feature and evaluator versions.

The projection theorem concerns exact target pairs. Only the actual forward
loss supports accepting fitted weights. The head solve, geometric inverses,
control fit, forwards and retention evaluations all count as work, even with
zero cell VJP calls. Classification labels can supply explicit numeric
targets, but the theorem remains about squared error, not cross entropy,
accuracy, unknown examples or long-horizon return. This is a limited
task-to-internal-target bridge, not full representation pretraining.
