# Forward sensitivities of six shared moving-implicit control parameters

## 1. Scope and prior implementation

This is a conventional forward-differentiation and damped Gauss-Newton
baseline for the frozen `MovingImplicit` discrete map. It is gradient-based
optimization without a reverse sweep. Forward differentiation is already
implemented elsewhere in this repository: the original HCSNQ001 pilot used
four forward JVPs for body SGD, and the R19 solver propagated thirteen QVI
branch sensitivities. See the source review in README.md. The present
integration differs in its endpoint implicit phase dynamics, six fixed
shared control parameters, whole-sequence squared objective, and nonlinear
free-replay line search. It is not a new differentiation principle.

Inputs \(z_t\in\mathbb R^2\) are fixed externally. There are six parameters,
\(\Theta\in\mathbb R^{3\times2}\), independent of the horizon:

\[
r_t=(u_t,\ell_t)=[z_t^T,1]\Theta,\qquad
\bar b_t=b_-+(b_+-b_-)\sigma(\ell_t).
\]

The physical coefficients and fixed affine output head are not trained.
The initial state is fixed in training. Initial-state sensitivities are
computed separately for numerical validation. No one-hot time features or
hidden target-generating model weights are used.

## 2. Differentiate the actual implicit step

Let the old state be \((x,v,b)\), the next state be \((z,v',b')\), and set

\[
D_h=1+h\epsilon\gamma,\quad d=1+h\kappa+h^2\epsilon/D_h,\quad
q=e^{-\lambda_bh},\quad\beta=1-q.
\]

The frozen map satisfies

\[
b'=qb+\beta\bar b,\quad v'=(v+h\epsilon z)/D_h,\quad
G=dz+h a_c c(z;b')+h a_p P(z;b')-x-hu+hv/D_h=0.
\]

At the actual numerical endpoint evaluate the analytical channel derivatives
and define

\[
J=d+h(a_c c_x+a_pP_x)>0,\qquad G_b=h(a_c c_b+a_pP_b),\qquad
s_b=(b_+-b_-)\sigma(\ell)[1-\sigma(\ell)].
\]

The existing positive uniform root margin supplies the uniqueness and
implicit-function premise. The rows of the next-position derivatives are

\[
z_w=\frac{(1,-h/D_h,-G_bq)}J,\qquad
z_r=\frac{(h,-G_b\beta s_b)}J.
\]

Consequently the state and raw-control Jacobians are

\[
A_t=\begin{pmatrix}z_w\\(h\epsilon/D_h)z_w+(0,1/D_h,0)\\(0,0,q)\end{pmatrix},
\qquad
B_t=\begin{pmatrix}z_r\\(h\epsilon/D_h)z_r\\(0,\beta s_b)\end{pmatrix}. \tag{1}
\]

The pair observation derivative is
\(H_t=\left(\begin{smallmatrix}1&0&-1\\P_x&0&P_b\end{smallmatrix}\right)\).
These formulas are evaluated directly in `local_jacobians`; no transpose
of a cell pullback, VJP, reverse tape, or finite-difference training derivative
is used. The implementation computes \(q\) and \(\beta\) with the same
`exp` and `-expm1` conventions as the frozen forward. It evaluates the sigmoid
slope using \(e^{-|\ell|}/(1+e^{-|\ell|})^2\).

The formulas differentiate the unique mathematical implicit root, evaluated
at its finite approximation. They do not differentiate the Brent iteration
path or establish exact floating-point derivatives. Actual scalar root
residuals are retained, and independent finite differences check the composed
trajectory at the qualified parameters.

## 3. Finite-horizon forward propagation

Vectorize \(\Theta\) in row-major order. Its direct raw-control derivative is
\(D_t=[z_t^T,1]\otimes I_2\in\mathbb R^{2\times6}\). From \(S_0=0\),

\[
S_t=A_tS_{t-1}+B_tD_t. \tag{2}
\]

For a fixed head \(\widehat y_t=p_tW+a_0\), the output derivative is
\(\mathcal J_t=W^TH_tS_t\). Stacking all time/output rows gives the
Jacobian of the actual full-sequence output, not a collection of independently
teacher-forced steps. For initial-state derivatives use \(E_0=I_3\) and
\(E_t=A_tE_{t-1}\). The qualification propagates both sets of columns.

The direct Kronecker term assumes inputs independent of states and the
parameters. State-dependent features would also contribute their state
derivatives to (1)-(2); this module deliberately does not implement that case.
Storage/work grows with the number of sensitivity columns. The small constant
parameter count here is material and does not establish favorable scaling
for millions or billions of weights.

## 4. Fixed retained actions and damped Gauss-Newton

If fixed retained feature rows form \(K\), require \(K\Delta\Theta=0\).
Let \(Q\) be an orthonormal basis for the nullspace of \(K\otimes I_2\).
The qualification uses \(K=(0,0,1)\), preserving both intercept controls,
so four of the six coordinates remain free. Under exact arithmetic this
preserves any all-zero-input trajectory from the same initial state by
causal induction. Finite rank thresholds and leakage are numerical
diagnostics; the retained trajectory is also replayed independently.

Let \(e\) stack the actual prediction-minus-goal residuals, and put
\(J_Q=\mathcal JQ\). Solve the augmented least-squares problem

\[
\delta=\arg\min_d\|e+J_Qd\|_2^2+\lambda\|d\|_2^2,
\qquad\Delta\theta=Q\delta,\quad\lambda>0. \tag{3}
\]

Writing \(g=J_Q^Te\), the squared-loss directional derivative is
\(2g^T\delta=-2(\|J_Q\delta\|^2+\lambda\|\delta\|^2)<0\) when
\(g\ne0\). Multiplying the direction by a positive trust-radius scale
preserves descent. Smoothness then gives a sufficiently small descent step
in exact arithmetic. A finite line-search budget, numerical resolution,
rank restriction, or a zero reduced gradient can nevertheless prevent a
returned update. Damping does not imply global optimality.

Every candidate is run from the original initial state with its actual
shared weights. Armijo and strictly resolved actual squared-loss decrease
are both required before it is returned. Stale weights, changed problem
identity and nonfinite inputs are rejected; rejected updates return the
unchanged weights. The task and complete numerical Trace contents are bound
by recomputed digests, including baseline predictions and loss. These are
ordinary consistency checks, not authentication of arbitrary Python objects.
An intentionally incorrect observation derivative during a new forward
construction produces an internally bound sign-reversed tangent; actual free
replay must still reject its falsely predicted descent direction.

The update is a stateless returned suggestion, not an atomic editor or a
persistent model store. Its retained-action check is linear and assumes the
declared fixed input features. It does not replay retained trajectories on
every candidate; the qualification separately measures a full retained
free rollout before and after training.

## 5. Evidence and cost accounting

`PROTOCOL.json` fixes a 64-step task with explicit numerical input and goal
formulas, six stored parameters, four free parameters, and an eight-update
budget. The objective has 128 scalar residuals. Its feasible output manifold
still has at most six local parameter directions, so this is least-squares
optimization, not exact realization of arbitrary per-time targets.

All successful implicit-step calls and their reported scalar equation
evaluations are counted, including baseline linearizations, every accepted
or rejected candidate replay, final evaluation, finite differences, and
retained checks. Tangent work records the number of propagated columns per
step and extra local Jacobian evaluations. Model setup separately counts
boundary-cost inversions and their cost-excess evaluations. An independent
step wrapper checks the ledger, and a raising pullback wrapper checks that
no reverse derivative route was used.

If a step fails internally, its attempted call is counted but unavailable
internal equation evaluations cannot be reconstructed; failed-step counts
must then be disclosed. The qualified execution has a separate explicit
check for zero such failures. Timings and operation counts include the
specified training/validation scopes, not a same-objective reverse-mode
benchmark. No speed, generalization, spiking-quality, or multimodal-model
advantage is inferred from this synthetic training result.
