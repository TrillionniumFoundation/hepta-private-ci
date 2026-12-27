# Reachable radial targets for inverse-force editing: v3

This is an adaptive continuation of
[`inverse_force_20261221`](../inverse_force_20261221/PROTOCOL.json). In the
executed v2 attempt, all four registered scales were rejected because an
inverse-sigmoid target exceeded one; no drive QP or parameter patch was reached.
The fixed-head CE checks succeeded for the 4-by-256 requested targets.
Those observations motivated v3. This is not an outcome-blind continuation of
the original preregistration, and v2's protocol, code and results remain intact.

The v3 change is one positive scalar per example, applied to the entire
eight-dimensional feature target before all four trajectory scales. It preserves
the v2 CE descent direction while restricting its prescribed trajectories to
the boundary controller's reachable set. It does not establish that the fitted
autonomous model follows those trajectories.

The unchanged model is
[`hcsn_qvi.rs`](../../../codex-rs/hepta-neuron/src/hcsn_qvi.rs). The fixed-head
descent proof, inverse-force regression and finite-difference trajectory-error
bound are in [v2 METHOD.md](../inverse_force_20261221/METHOD.md). The earlier
[continuous full-feedback analysis](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c3a090dc05ece8a6c821cd9fc39fd489ec33d38b/research/hcsn_continuous_boundary/mathematics/fv_adjoint/FULL_FEEDBACK_ADJOINT.md)
has its own stated prerequisites; the finite-grid reachability proof below
neither depends on a new continuum claim nor asserts mathematical priority.

## 1. Original path and affine inverse-sigmoid perturbation

Fix one example and its current free trajectory. Use n=1,...,N with N=80 and
upper cells i=4,...,7. Let `b^0_{i,n}` denote post-step boundaries and
`v^0_{i,n}` the velocity during step n, so

\[
b^0_{i,n}=b^0_{i,n-1}+dt\,v^0_{i,n},\qquad
q^0_{i,n}=\frac{b^0_{i,n-1}+v^0_{i,n}/\lambda-LOW}{SPAN}.
\]

The proof assumes that every relevant original inverse target is strictly
inside `(0,1)`. The implementation must check this on the observed floating-point
trace. A baseline sigmoid rounded to an endpoint does not satisfy this premise.
Here `lambda=1.5`, `dt=.0125`, `SPAN=.4`, and `lambda*dt=.01875`.

Let d be the uncapped eight-dimensional v2 head direction, k its whole-vector
cap factor, and `Delta f=k*d`. Use exactly the original templates

\[
u_n=n/N,\quad \phi_n=\frac{u_n(1-u_n)}{(N^2-1)/(6N^2)},\qquad
\psi_n=u_n-\frac{N+1}{2N}\phi_n,
\]

with both initial template values zero. The unscaled physical perturbations are

\[
\delta b_{i,0}=0,\qquad
\delta b_{i,n}=\frac{SPAN}{2}
 (\Delta f_{i-4}\phi_n+\Delta f_i\psi_n),
\]

where feature indices 0,...,3 are means and 4,...,7 are final values. Define

\[
\delta q_{i,n}=\frac{\delta b_{i,n-1}
       +(\delta b_{i,n}-\delta b_{i,n-1})/(\lambda dt)}{SPAN}.
\]

For a common per-example radial factor beta and a registered scale s, prescribe
`b^*_{i,n}=b^0_{i,n}+s*beta*delta_b_{i,n}`. Computing the forced velocity by
boundary differencing gives the exact identity

\[
q^*_{i,n}=q^0_{i,n}+s\beta\,\delta q_{i,n}.\tag{1}
\]

This follows by substituting the perturbed old and new boundaries into the
inverse-controller formula. It requires the previous **forced** boundary, not
the original previous boundary, when constructing the actual forced step.

## 2. One radial factor preserves every target slack

For each upper-cell/time row with nonzero delta_q, form its directional distance
to the relevant sigmoid endpoint:

\[
R_{i,n}=\begin{cases}
(1-q^0_{i,n})/\delta q_{i,n},&\delta q_{i,n}>0,\\
q^0_{i,n}/(-\delta q_{i,n}),&\delta q_{i,n}<0.
\end{cases}
\]

Zero-direction rows impose no restriction. Let B be the minimum of these
positive ratios, or positive infinity when every direction is zero, and set

\[
\beta=\min(1,B/2).\tag{2}
\]

**Proposition 1: strict reachability with relative slack.** For finite input
quantities and original targets strictly inside `(0,1)`, beta is positive in
exact arithmetic. Every registered `0<s<=1`, cell and time satisfies

\[
q^*_{i,n}\ge\tfrac12q^0_{i,n}>0,\qquad
1-q^*_{i,n}\ge\tfrac12(1-q^0_{i,n})>0.\tag{3}
\]

**Proof.** Finitely many nonzero finite rows have positive finite ratios, so
their minimum is positive. If there are none, beta=1. For a positive direction,
`s beta<=beta<=B/2<=R/2`, hence its increase is at most `(1-q0)/2`; the lower
slack only increases. For a negative direction, its decrease is at most q0/2;
the upper slack only increases. A zero direction leaves both slacks unchanged.
This proves both inequalities simultaneously for all rows and scales. ∎

For the registered largest scale s=1, equation (2) is the largest common factor
in `[0,1]` satisfying these particular half-slack constraints. If `B/2<1`, a
finite limiting row attains B and any larger factor violates that row's
half-slack requirement. This is maximality under the reserved-slack criterion,
not under the looser condition of merely remaining somewhere inside `(0,1)`.

One beta is shared by all eight feature coordinates and all four target scales
for this example. Independent per-cell or per-feature factors would rotate the
head direction and would not inherit the CE proof below.

## 3. Boundary, velocity and probability-law admissibility

**Proposition 2.** Under Proposition 1 and a valid original initial boundary,
every prescribed boundary remains in `[LOW,HIGH]`, and every forced velocity
satisfies `abs(v)<=lambda*SPAN=.6`.

**Proof.** Equations (1) and the inverse definition give

\[
b^*_{i,n}=(1-\lambda dt)b^*_{i,n-1}
       +\lambda dt(LOW+SPAN\,q^*_{i,n}).
\]

This is a convex combination because `0<lambda*dt<1`, and its target is strictly
inside the interval by (3). Induction preserves the interval. Moreover,
`v=lambda*(target-b_old)`, whose absolute value is at most lambda times the
interval width. In exact arithmetic this inequality is strict when the target
is interior. ∎

The same constants keep reset gaps in `[.25,.65]`. Relative drift remains in
`[-1.1,.1]`, so the original centered finite-volume rates and stay probabilities
remain admissible under the existing fixed-grid invariance proof. The original
new-frame B3 reset, exact FIFO and escape ledger are unchanged. These analytic
implications do not replace the original finite-precision `law_step` checks.

## 4. The head descent direction survives radial feasibility scaling

The frozen head has logits `W^T f+a`, with `A=WW^T`. Version 2 defines

\[
r=e_y-\operatorname{softmax}(\ell),\qquad
d=(A+\lambda_f I)^{-1}Wr,\quad\lambda_f=1.
\]

Its CE feature Hessian is bounded globally by A/2, because
`diag(p)-p p^T<=I/2`. The mean/final template identities imply that a feasible
forced path realizes exactly

\[
f^*=f+\alpha d,\qquad \alpha=k\beta s\in(0,1].
\]

Therefore the same finite-step inequality holds:

\[
L_f(f^*)-L_f(f)
\le-\alpha\left[(1-\alpha/4)d^TAd+\lambda_f\|d\|_2^2\right]\le0.\tag{4}
\]

It is strict for a nonzero d in exact arithmetic. This proof does not require
beta to be differentiable as a function of parameters, since it applies to any
realized scalar in `(0,1]`. It does require one common scalar multiplying the
entire direction. Per-example factors may differ; the pointwise CE inequalities
then also imply the corresponding mean inequality on the fixed panel.

The piecewise minimum belongs to target construction. It does not alter the
primal dynamical equations or their established fixed-grid differentiability.

For a computed head-solve residual `e=(A+lambda_f I)d-Wr`, add `alpha e^T d` to
the right-hand side. Actual forced-feature roundoff adds its own fixed-head
error. These are numerical qualifications of the exact target inequality,
rather than body-gradient computations.

This method uses the analytic output CE derivative and a small feature-space
solve. It avoids body BP/JVP/VJP, but it is not a completely derivative-free
training algorithm. Labels and the fixed head supply global target information.

## 5. What the feasibility proof does not guarantee

**No uniform positive step size.** Original sigmoid slack can be arbitrarily
small. Equations (2)--(3) imply positivity for a fixed finite exact trace, but
not a checkpoint-independent lower bound on beta. As beta tends to zero, the
guaranteed CE improvement also tends to zero. Giving beta an artificial positive
floor can violate the very reachability condition it is meant to preserve.

**Floating-point endpoints and cancellation.** A valid primal model can produce
an original sigmoid or reconstructed q0 rounded to 0 or 1. Such a trace must be
reported and rejected by this protocol; multiplying the feature direction does
not supply the missing original strict slack. In finite precision, beta can
underflow, scaled displacements can round away, and boundary differencing can
lose small increments. The half-slack proof is not an absolute rounding-error
bound when the original slack itself is at machine precision. No q, boundary,
velocity or beta clipping may be used to hide a failed check.

If recorded underflow gives beta=0, the requested feature change is zero and
alpha=0. Inequality (4) then reduces to equality and supplies no strict progress
claim. Such cases must remain distinguishable from positive, effective edits.

**Inverse-drive conditioning.** The inverse-sigmoid derivative is
`1/(q*(1-q))`. Relative preservation of the old slack does not give a uniform
absolute slack bound, so small-slack traces can still yield sensitive inverse
drives or difficult shared regressions.

**Autonomous reproduction remains a fitting problem.** All samples and times
share only eight effective coefficients per upper cell. Positive gains, the
fixed raw anchor and standardized ridge generally prevent exact collocation
fitting. The exact-fit induction and finite-difference residual-to-logit bound
in v2 still apply, now with `alpha=k*beta*s`. If that bound gives free/forced
logit error at most epsilon and the descent magnitude in (4) is D_alpha, then

\[
L_{\rm free}-L_{\rm current}\le-D_\alpha+2\epsilon
\]

in exact arithmetic. Thus `2 epsilon<D_alpha` is a sufficient condition for
actual CE descent, not a claim that the fitted model satisfies it. The original
fresh free-rollout CE/correct-count acceptance rule remains necessary. A CE
target guarantee also does not assert that classification accuracy increases.

## 6. Required evidence and interpretation

The implementation should retain each example's original target identity,
common beta, limiting constraint, original and resulting target slack, target
displacement magnitude, and feasibility status. It must verify actual forced
inverse targets and the same mean/final feature identities after scaling.
Head-target diagnostics use the combined factor `k*beta*s`, not the previous
factor `k*s`. Extremely small or numerically zero factors remain visible; they
must not be replaced by an undisclosed lower bound.

The additional current-trace pass needed to construct radial factors, its
successful and rejected examples, and all later collocation, fitting and free
evaluation work belong in the timing and counters. No claim of equal compute
budget with the reverse-SGD reference follows from sharing 32 mutable
parameters. The v2 reference itself computes a complete VJP before selecting
upper coordinates; it is not an optimized upper-only adjoint.

This v3 protocol is explicitly an adaptive methodological response to the
observed v2 reachability failure. Its fresh execution can test whether radial
feasibility opens the regression stage and whether any resulting edit passes
the fixed fit acceptance rule. It does not erase the v2 negative result, create
an independent development set, or establish a multimodal/foundation-model
training advantage.
