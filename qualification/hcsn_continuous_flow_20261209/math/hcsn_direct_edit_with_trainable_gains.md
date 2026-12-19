# Direct boundary-target editing with both feedback gains trainable

This extends the supplied-target construction in
`hcsn_cost_feedback_and_direct_edit.md`. It is an exact-real optimization
construction, not a new task-training result or a speed measurement. The
financial shape, active observation domain and cost window remain fixed.
Internal target boundaries must be given, strictly inside the cost window.

## 1. A finite-coordinate gain domain

Let `L_kappa=(K_h-K_l)/4`, and retain positive bounds N_max and M_N for
N and |N_K|. Choose 0<q_max<1 and 0<epsilon<1/3. Write

\[
g_E=\frac{q_{max}}{L_\kappa N_{max}}u_E,
\qquad
g_N=\frac{q_{max}}{L_\kappa M_N}u_N.
\]

Require the two normalized gains to lie in the closed triangle

\[
\mathcal T_\epsilon=
\{(u_E,u_N):u_E\ge\epsilon,\ u_N\ge\epsilon,
\ u_E+u_N\le1-\epsilon\}.
\]

The three softmax probabilities `(u_0,u_E,u_N)` with
`u_0=1-u_E-u_N` are then all at least epsilon. They have finite raw coordinates

\[
\ell_E=\log(u_E/u_0),\qquad
\ell_N=\log(u_N/u_0),
\]

and softmax of `(0,ell_E,ell_N)` recovers them. The contraction constant is
bounded by `q_max(u_E+u_N) <= q_max(1-epsilon)<1`. This stricter triangle is
used to make a direct edit representable by finite raw gains; it does not
change the broader softmax parameterization used by a BP implementation.

## 2. The parameter problem is a convex quadratic program

For each supplied target c_s*, compute K_s*=K(c_s*), the target U_s,N_s, and

\[
z_s^*=\operatorname{logit}
\frac{K_s^*-K_l}{K_h-K_l}.
\]

Let H contain the external feature rows and a constant column. Define a
two-column matrix B by

\[
B_{sE}=\frac{q_{max}U_s}{L_\kappa N_{max}},
\qquad
B_{sN}=-\frac{q_{max}N_s}{L_\kappa M_N}.
\]

With w containing all linear and bias coefficients and u=(u_E,u_N), solve

\[
\boxed{\min_{w,\,u\in\mathcal T_\epsilon}
\frac12\|Hw+Bu-z^*\|_2^2
+\frac\lambda2(\|w\|_2^2+\|u\|_2^2),\quad \lambda>0.}
\]

This penalizes the constant column and the normalized gains. It is not the
same objective as the frozen-head CE study. Positive lambda makes the
quadratic strictly convex, so the feasible problem has a unique minimizer.

For fixed u,

\[
w(u)=(H^TH+\lambda I)^{-1}H^T(z^*-Bu).
\]

Eliminating w leaves a strictly convex quadratic in only two variables,
`phi(u)=u^T S u/2-t^T u+constant`. Here S is the positive Schur complement
of the full ridge Hessian. The complete constrained solution can be found
with one factorization and finitely many two-dimensional calculations:

1. Consider `u_free=S^{-1}t` if it lies in the triangle.
2. On each of the triangle's three closed edges `u=v+alpha*d`, minimize
   analytically at
   `alpha=clip(d^T(t-Sv)/(d^T S d),0,1)`.
3. Evaluate phi at these feasible candidates and select its minimum, then
   recover w(u) and the finite raw-gain logits.

The clipped segment coordinate is the exact constrained edge minimizer;
it does not clip a financial value or hide an inadmissible state. The edge
endpoints include the vertices. Strict convexity and the decomposition into
interior, edges and vertices prove that this finite candidate set contains
the unique optimum. No backpropagation is needed to solve this parameter
problem. Matrix factorization, target construction and conditioning remain
real computational costs.

## 3. From algebraic fit back to the actual implicit neuron

For a record s, define `e_s=H_s w+B_s u-z_s*`. At its desired K_s*, the
edited neuron's controller sees exactly `z_s*+e_s`. Since the edited gains
are still in the triangle, its actual fixed point is unique and

\[
\boxed{
|K_{edited,s}-K_s^*|
\le\frac{L_\kappa}{1-q_{max}(1-\epsilon)}|e_s|.}
\]

The physical-boundary error is at most this quantity times the maximum of
|db_neural/dK| on the same cost interval. If a compatible exact fit is
obtained, uniqueness gives exact realization of the target boundary.
Positive ridge regularization need not produce an exact fit even when an
unregularized feasible interpolant exists; the residual bound still applies.

Consequently both dual-channel gains and all linear controller coefficients
can be directly edited when meaningful internal boundary targets are given.
The constrained solver does not infer those internal targets from final
labels, prove improved task generalization, or establish a training-time
advantage over BP. Exact compatible targets can be realized layer by layer
in a feedforward architecture. Approximate multilayer fits require the usual
propagation of feature and boundary errors; arbitrary recurrent coupling
edits also need their global contraction constraints.
