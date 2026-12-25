# Independent review: editing linear controllers and both feedback gains

This is a mathematical, read-only review of
`hcsn_direct_edit_with_trainable_gains.md`. It adds to `REVIEW.md` without
changing that earlier review or its frozen five-source manifest. No QP solver,
network forward, numerical oracle, fit or timing experiment was executed for
this review.

Reviewed source SHA-256:
`b9ee78a173bbd37bb78d748104ce223dc9e55ad13c2ec906e4bd10c3b3822cc8`.

## Conclusion

The finite gain domain, ridge Schur reduction, three-edge solution and
fixed-point residual bound are correct under the document's stated fixed
generator, compact cost interval and active-state assumptions. This supplies
a direct constrained edit for a neuron when its internal boundary targets
are given. It does not supply those targets from external task labels.

## Gain coordinates and feasibility

For `0 < epsilon < 1/3`, the triangle has vertices
`(epsilon,epsilon)`, `(1-2epsilon,epsilon)` and
`(epsilon,1-2epsilon)`. It is nonempty, closed and convex. All three
probabilities `(1-u_E-u_N,u_E,u_N)` are at least epsilon, so both raw
softmax coordinates `log(u_E/u_0)` and `log(u_N/u_0)` are finite, including
on each constrained edge. This is a sufficient compact subdomain of the
broader softmax gain parameterization.

Since the fixed financial functions and their bounds do not depend on the
chosen gains, the controller derivative bound is

\[
 |G_K|\le L_\kappa(g_E N_{max}+g_N M_N)
 =q_{max}(u_E+u_N)\le q_{max}(1-\epsilon)<1.
\]

The negative sign in the N-column of the design matrix matches the
controller `z + g_E U - g_N N`. The target logit requires a strictly interior
cost. An endpoint cost cannot be represented by a finite raw controller.

## Convex elimination and the finite candidate set

Write `A=H^T H+lambda I` and
`P_lambda=I-H A^{-1}H^T`. The two-dimensional reduced coefficients are

\[
 S=B^T P_\lambda B+\lambda I_2,
 \qquad t=B^T P_\lambda z^*.
\]

The joint Hessian is `[H B]^T[H B]+lambda I`, hence positive definite for
`lambda>0`; its Schur complement S is positive definite as well. This
statement also holds when H or B is rank deficient. The specified objective
regularizes the bias column and the normalized gain coordinates. It is not
ridge regularization of the raw softmax logits, and it is not the CE objective
of the earlier readout experiment.

For an edge `u=v+alpha*d`, with d connecting its endpoints, its restricted
quadratic has positive second derivative `d^T S d`. Therefore

\[
 \alpha_* = \operatorname{clip}_{[0,1]}
 \frac{d^T(t-Sv)}{d^T S d}
\]

is its exact minimizer. The feasible unconstrained minimizer, when present,
and the three edge minimizers exhaust all possibilities for a minimum of a
strictly convex differentiable quadratic on the triangle. Clipping includes
both endpoints; no separate vertex search is needed. The resulting joint
solution is unique. A stable implementation should use solves/factorization
instead of explicitly forming inverse matrices, and retain conditioning and
target-construction costs. No numerical implementation has yet been reviewed
or qualified here.

## Residual bound for the edited implicit neuron

At the desired cost K*, the edited feedback expression equals the desired
finite logit plus `e=Hw+Bu-z*`. Thus

\[
 |G_{edited}(K^*)-K^*|\le L_\kappa |e|.
\]

The edited gains stay in the same triangle, so its actual fixed point is
unique and

\[
 |K_{edited}-K^*|
 \le \frac{L_\kappa}{1-q_{max}(1-\epsilon)}|e|.
\]

Multiplication by the maximum physical-boundary slope on the fixed compact
cost interval gives the stated physical-boundary error bound. The argument
uses the edited gains' contraction bound; it does not assume the old gains
are retained. Positive ridge may leave a residual even when an unregularized
compatible interpolation exists, which the document explicitly preserves.

For a feedforward network, exact compatible internal targets can be realized
in layer order if each downstream feature matrix is built from the already
realized upstream targets. For approximate fits, the displayed one-cell
bound does not remove upstream feature errors: their propagation and any
global recurrent contraction still need to be controlled separately.

## Scope retained

The derivation is a convex, target-conditioned controller edit, including
both gains. It is not a general solution of task-label training, proof of
generalization, a speed advantage, a full-physical-parameter edit or an
executed QP experiment. The claimed finite algorithm is classical convex
quadratic minimization specialized to two constrained gain coordinates;
no new general optimization theorem is required.
