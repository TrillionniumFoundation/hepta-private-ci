# Common descent in one positive-definite curvature metric

This final independent experiment preserves the frozen feasible target, original
parameters, two earlier aggregate-GN records and Euclidean Pareto record. It
changes only the common-descent direction construction in a separately declared
module. The numeric protocol is fixed before execution. An unsuccessful or tiny
improvement is an outcome to retain, not permission to tune the experiment.

## 1. Known structure and exact assumptions

The minimum-norm two-gradient segment construction is established MGDA; see
Sener and Koltun, **Multi-Task Learning as Multi-Objective Optimization**,
NeurIPS 2018, [primary paper, Sections 3.1 and 3.2, equation (4)](https://proceedings.neurips.cc/paper/2018/file/432aca3a1e345e339f35a30c8f65edce-Paper.pdf).
Applying that convex projection in a common positive-definite inner product is
the preconditioned form of the same optimization structure. We do not claim a
new algorithm, and do not attribute this particular output-Jacobian metric to
that paper or use its later representation-level upper-bound approximation.

Let the row-major parameter vector have six entries. Orthonormal columns of `Q`
span the kernel of `K tensor I2`, with `K=(0,0,1)`, retaining both control
intercepts. Let `L1` and `L2` be the actual margin and Risk SSEs over 64 times.
At the current point assume both objectives are differentiable and all stated
derivatives are finite. The frozen implicit unique-root derivative applies on
its smooth branches; trajectories hitting the nonsmooth upper clipping point
are excluded from this differentiable argument. The implementation records the
computed branch distance and refuses an exact equality.

Write `J` for the `128 by 6` full-trajectory output Jacobian and `JQ=J Q`.
The reduced objective gradients are

\[
 g_i=Q^T\nabla L_i=2(J_iQ)^Tr_i,\qquad i=1,2.
\]

Use one common matrix at the current point:

\[
 B=J_Q^TJ_Q+\lambda I,\qquad \lambda=10^{-3},\qquad M=B^{-1}.
\]

For exact finite `JQ` and positive `lambda`, `B` is symmetric positive definite:
`z^T B z=||JQ z||^2+lambda ||z||^2>0` for nonzero `z`. Its inverse `M` is also
SPD. This is a regularized output-Jacobian Gram matrix, not a claim that the
exact objective Hessian is positive definite. The actual objectives have no
added parameter penalty; `lambda` stabilizes the direction's metric only.

The factor two in each SSE gradient is retained. `B` uses precisely `JQ^T JQ`
as prescribed, not an unannounced factor-two Hessian or a rescaled direction.

## 2. Projection in the common metric

Choose the minimum of `g^T M g` on the gradient segment:

\[
 g_*=a g_1+(1-a)g_2,
 \quad a\in\arg\min_{s\in[0,1]}[s g_1+(1-s)g_2]^T
 M[s g_1+(1-s)g_2].
\]

For unequal gradients the SPD denominator is positive, and

\[
 a=\operatorname{clip}_{[0,1]}
 \frac{g_2^TMg_2-g_1^TMg_2}
 {(g_1-g_2)^TM(g_1-g_2)}.
\]

Equal gradients allow any coefficient; use `1/2`. The projection's variational
inequality gives

\[
 (g_i-g_*)^TMg_*\ge0\quad(i=1,2).
\]

With the actual parameter direction `d=-Q M g*`,

\[
 \nabla L_i^T d=-g_i^TMg_*\le-g_*^TMg_*.
\]

If `g*` is nonzero, the SPD quadratic form is strictly positive and both
directional derivatives are strictly negative. Exact linear retained actions
remain unchanged because `(K tensor I2)Q=0`.

If `g*=0`, zero is in the convex hull of the reduced gradients. The associated
first-order Pareto stationarity condition is independent of which SPD metric
was chosen: it says no direction strictly descends both to first order within
the retained affine subspace. It does not establish local/global Pareto
optimality, a global non-dominated update result, or impossibility of improving
one objective with zero first-order change in the other.

The matrix may vary between iterations. No derivative of `M(theta)` is needed
in the displayed current-point directional derivative: the direction is fixed
while taking that derivative and throughout its line search. This must not be
recast as the complete gradient of a scalar proxy with parameter-dependent
weights or metric; such a proxy would be a different assertion.

## 3. Correct whitening without an explicit inverse

Factor `B=L L^T` with a lower triangular Cholesky factor. For the two-column
gradient matrix `G=[g1,g2]`, solve

\[
 LZ=G,\qquad L^T W=Z.
\]

Then `W=M G` and `g^T M g=||L^{-1}g||^2`. Apply the frozen Euclidean segment
projection to the **columns of Z**, obtain `a`, and form

\[
 w_*=aW_{:,1}+(1-a)W_{:,2}=Mg_*,\qquad d=-Qw_*.
\]

Projecting the columns of `W` in the Euclidean norm would instead use an `M^2`
metric, and would not implement the claimed formula. The code uses `Z`.
It performs one NumPy Cholesky and two explicit SciPy triangular-solve calls,
each with two RHS columns. No dense inverse, general linear solve, condition
number SVD or eigendecomposition is hidden in the diagnostic code.

The code stores `B`, `L`, `Z`, `W`, the raw gradients and both combinations.
It checks finite positive pivots, scaled factorization and solve residuals, and
the actual original-gradient dot products `-g_i^T w*`. Their discrepancy from
the whitened dot products is reported. Nonfinite quantities, failed numerical
SPD factorization, inconsistent computed zeros, and unresolved projection or
retention conditions cause refusal rather than an accepted update.

Real-arithmetic SPD from `lambda>0` does not prove that arbitrarily large or
ill-conditioned floating-point Gram matrices are representable as SPD. The
numerical checks remain explicit. Residual thresholds and branch distances are
ordinary binary64 diagnostics, not new interval enclosures or a proof of every
rounding operation.

## 4. Actual gates, fixed budget and limited guarantee

Use exactly eight iterations at most, alpha initially one, and at most sixteen
halvings. No trust clipping, direction normalization, per-channel normalization
or target-dependent parameter sweep is added. Both full free-run losses must
separately satisfy

\[
 L_i(\theta+\alpha d)\le L_i(\theta)+10^{-4}\alpha\nabla L_i^Td,
\]

and

\[
 L_i(\theta)-L_i(\theta+\alpha d)>
 \max(10^{-12},64\epsilon_{\rm mach}\max(1,L_i(\theta))).
\]

An accepted candidate therefore decreases both recorded actual losses. A failed
metric or finite search returns the unchanged parameters. Finite rejection is
not a stationarity proof. Even with exact smooth objectives and a nonzero common
direction, the finite search grid and absolute numerical decrease floor can
prevent acceptance. A zero computed combination is not promoted to an exact
global theorem.

The fixed-input retained action constraint is supplemented by an independent
16-step zero-input before/after free replay. It does not establish retention for
arbitrary other inputs. The routine returns stateless suggestions and does not
mutate a persistent model store.

## 5. Prespecified controls and complete work

The opposite-gradient algebra case uses `B=I2` and counts its Cholesky and both
triangular solves. An indefinite matrix must fail the attempted Cholesky; a NaN
matrix must be rejected before factorization. The wrong-observation-derivative
control is constructed inside one original forward factory call, then the
correct derivative is restored before evaluating its candidates. It does not
manually alter and re-sign a Trace. Unexpected acceptance is preserved as a
failed qualification, without replacing the example.

Metric requests, reduced-output Gram constructions, gradient pairs, combinations,
attempted/successful/failed Cholesky and triangular solves, and RHS columns are
counted separately. An independent API wrapper verifies the actual numerical
linear algebra calls. Nullspace SVDs, all forward/tangent passes, successful-step
root counts, all candidate replays and retained replays retain the prior work
ledger. Failed steps' internal root costs remain unknown; completed roots are
not mislabeled as the total when failures occur. Model setup and analytic field
calls have separate independent counters.

Exact target bytes are reused from the earlier feasible-target artifact; no new
physical witness replay or target-generation cost is falsely claimed. The source
manifest explicitly adds the frozen `pareto.py` helper, which was absent from
the feasible parent's source set.

This is the final prespecified scientific execution in this audit round. It is
followed by stored-evidence verification and publication only. The result cannot
establish novelty, training advantage, speed, generalization, real-task quality,
spiking fidelity, global Pareto/NDU optimality or large-model competitiveness.
