# Affine controller edits from supplied cost or boundary targets

This document specifies the exact-real problem solved by
[edit.py](edit.py). It edits only the controller input matrix \(U\) and
bias, with the state feedback \(V\), field coupling \(W\), raw coupling
parameters, encoder \(E,\xi\), physical constants and discretization fixed.
It is a target-realization operation. It does not discover useful targets
from labels or solve an end-to-end task objective.

## 1. The coupled cost controller at an anchor

At a supplied state summary \(s\) and input \(u\), the encoded coordinates are

\[
 x=x_{\rm lo}+(H-x_{\rm lo})\odot\sigma(s+Eu+\xi).
 \tag{1}
\]

The controller solves the unique admitted fixed point

\[
 K=F_\theta(K;s,u)
 =K_{\rm lo}+\Delta\odot
 \sigma\!\left(Uu+Vs+c+\sum_aW^a\phi_a(K,x)\right),
 \quad \Delta=K_{\rm hi}-K_{\rm lo}.
 \tag{2}
\]

Here \(c\) is the controller bias and the field channels are those already
defined by the fixed-H model. The existing cost contraction bounds apply.
For the present five-input, three-cell instance, the edit changes
\(3(5+1)=18\) coefficients in \(U,c\); other controller coefficients remain
fixed. It does not update a classifier head.

For each caller-supplied anchor \((s_j,u_j,K_j^*)\), require every target cost
strictly inside its box. Define

\[
 p_j={K_j^*-K_{\rm lo}\over\Delta},\qquad
 D_j=\operatorname{logit}(p_j)-Vs_j-\sum_aW^a\phi_a(K_j^*,x_j).
 \tag{3}
\]

All quantities on the right are known before the affine edit. In particular,
\(x_j\) is unchanged because \(E,\xi\) are fixed. The field evaluation is at
the requested \(K_j^*\), not at the pre-edit or edited equilibrium.

Write

\[
 X_j=(u_j^T,1),\qquad
 \Theta=\begin{pmatrix}U^T\\c^T\end{pmatrix}.
\]

The target is an exact fixed point if and only if

\[
 X_j\Theta=D_j.
 \tag{4}
\]

The implication follows by applying the logit or sigmoid to (2).
Uniqueness of the admitted cost fixed point means that an exact solution
to (4) realizes that requested equilibrium at this anchor.

The reduction is affine because only \(U,c\) are edited. Allowing \(E,\xi,V\)
or \(W\) to change would change the right side of (3); the same frozen
least-squares problem would no longer describe that broader edit.

## 2. Ridge realization and its residual

Stack anchors into \(X,D\), and let \(\Theta_0\) be the existing affine
parameters. For \(\lambda>0\), solve

\[
 \min_\Theta
 \|X\Theta-D\|_F^2+\lambda\|\Theta-\Theta_0\|_F^2.
 \tag{5}
\]

The Hessian is positive definite. The unique exact-real solution is

\[
 \Delta\Theta
 =(X^TX+\lambda I)^{-1}X^T(D-X\Theta_0),
 \qquad \widehat\Theta=\Theta_0+\Delta\Theta.
 \tag{6}
\]

The implementation uses an augmented least-squares solve for the increment,

\[
 \begin{pmatrix}X\\\sqrt\lambda I\end{pmatrix}\Delta\Theta
 \simeq
 \begin{pmatrix}D-X\Theta_0\\0\end{pmatrix},
\]

rather than explicitly forming a normal-equation inverse. It checks the
normal residual \(X^T(X\widehat\Theta-D)+\lambda\Delta\Theta\).

Let \(e=X\widehat\Theta-D\) and \(e_0=X\Theta_0-D\). Then

\[
 e=\left[I-X(X^TX+\lambda I)^{-1}X^T\right]e_0
   =\lambda(XX^T+\lambda I)^{-1}e_0.
 \tag{7}
\]

Using a thin singular-value decomposition \(X=Q_r\Sigma_rR_r^T\),
the same residual splits as

\[
 e=Q_r\operatorname{diag}\!\left({\lambda\over\sigma_i^2+\lambda}\right)
 Q_r^Te_0+(I-Q_rQ_r^T)e_0.
 \tag{7a}
\]

The orthogonal component is unchanged by \(\lambda\). It is the part of the
requested drive that the input affine design cannot realize, with
\(\|e\|_F\ge\|(I-Q_rQ_r^T)e_0\|_F\).
Reducing regularization can shrink the column-space component but cannot
remove this incompatible part. This is a representational limit, distinct
from ridge bias and from choosing useful targets.

Positive regularization generally leaves a nonzero realization residual,
even for consistent targets. At finite \(\lambda>0\), exact zero residual
requires the prior already to realize all anchors. Thus the word
realization does not mean that arbitrary requested targets are matched
exactly by the implemented regularized edit.

Without regularization, exact matching requires every column of \(D\) to
lie in the column space of \(X\). The number and geometry of anchor inputs
limit that representational capacity. Supplied target values are not
automatically jointly achievable.

### Single-anchor closed form

For one row \(a=X_1\), including its intercept coordinate,

\[
 \widehat\Theta
 =\Theta_0+
 {a^T(D_1-a\Theta_0)\over\lambda+\|a\|_2^2},
 \tag{8}
\]
\[
 e_1=-{\lambda\over\lambda+\|a\|_2^2}(D_1-a\Theta_0).
\]

This is the rank-one formula checked independently in the qualification.
It is not an end-to-end neural gradient update.

## 3. From drive residual to equilibrium error

Let the existing exact-real channel derivative bounds define the
nonnegative matrix

\[
 \overline G
 =\operatorname{diag}(\Delta/4)
   \sum_a|W^a|\operatorname{diag}(L_a),
 \qquad \|\overline G\|_\infty<1.
 \tag{9}
\]

The logistic derivative is at most \(1/4\). At a fixed anchor, (3) and the
realized drive residual \(e_j\) imply

\[
 |F_{\widehat\theta}(K_j^*)-K_j^*|
 \le \operatorname{diag}(\Delta/4)|e_j|.
 \tag{10}
\]

If \(\widetilde K_j\) is a numerical fixed-point approximation satisfying
\(\|F_{\widehat\theta}(\widetilde K_j)-\widetilde K_j\|_\infty\le\eta_j\),
the componentwise triangle and Lipschitz inequalities give

\[
 |\widetilde K_j-K_j^*|
 \le \overline G|\widetilde K_j-K_j^*|
      +\operatorname{diag}(\Delta/4)|e_j|+\eta_j\boldsymbol1.
\]

The inverse of \(I-\overline G\) is nonnegative, so

\[
 \boxed{
 |\widetilde K_j-K_j^*|
 \le (I-\overline G)^{-1}
 [\operatorname{diag}(\Delta/4)|e_j|+\eta_j\boldsymbol1].
 }
 \tag{11}
\]

If \(|\beta_i'(K_i)|\le B_i\) on the cost box, then

\[
 |\beta(\widetilde K_j)-\beta(K_j^*)|
 \le\operatorname{diag}(B)\,(I-\overline G)^{-1}
 [\operatorname{diag}(\Delta/4)|e_j|+\eta_j\boldsymbol1].
 \tag{12}
\]

These are anchor-specific error bounds for the instantaneous equilibrium
and its target boundary. Numerical evaluation uses the existing inflated
binary64 derivative estimates and scalar field/inverse evaluations.
The implementation is not an outward-interval proof: floating-point scalar
evaluation errors are not automatically certified by the displayed
controller residual \(\eta_j\). The exact-real theorem and its numerical
checks must be distinguished.

## 4. Desired next actual boundaries and reachability

The actual boundary is a dynamical state. It updates according to

\[
 b^+=q b+\alpha t,\qquad q=1-\alpha,\quad 0<\alpha<1,
 \qquad t=\beta(K).
 \tag{13}
\]

Realizing a target equilibrium boundary \(t\) does not instantly set the
actual \(b^+\) to \(t\).

For a specified current actual boundary \(b\) and desired next value \(d\),
the required target is

\[
 t_{\rm req}={d-qb\over\alpha},\qquad K^*=K_H(t_{\rm req}).
 \tag{14}
\]

The fixed-H compatible-cost map supplies \(K_H\). If the admitted target
boundary interval is \([b_{\rm lo},b_{\rm hi}]\), the closed reachable
envelope is

\[
 [qb+\alpha b_{\rm lo},\ qb+\alpha b_{\rm hi}].
 \tag{15}
\]

The current edit requires strict target costs, hence uses the strict
interior of this interval. Endpoint targets would require limiting
logistic drives rather than finite exact controller coefficients.
The public next-boundary preprocessing rejects targets outside this
strictly reachable interval rather than silently clipping them.

For the same old state and input as the anchor, if (12) bounds the realized
target-boundary error, the next actual-boundary error is bounded by an
additional factor \(\alpha\):

\[
 |\widetilde b^+-d|\le
 \alpha\,|\beta(\widetilde K)-\beta(K^*)|.
 \tag{16}
\]

The state summary used in the anchor must match that old population.
A different initial state or a later free-running trajectory changes the
summary and does not inherit this same-anchor statement.

## 5. What remains unchanged and what may change

The edit keeps \(W,V,E,\xi\) and all physical/configuration quantities fixed.
Consequently the admitted cost coupling budget \(\overline G\) is unchanged.
The existing whole-box state-feedback gain bound

\[
 \overline T=
 \operatorname{diag}(B)(I-\overline G)^{-1}
 \operatorname{diag}(\Delta/4)
 \left[|V|+\sum_a|W^a|\operatorname{diag}(M_a)X_{\rm enc}\right]
\]

is also unchanged, including its population-summary factors.
This does not turn an unpassed global sufficient stability inequality into
a passed one.

The actual operating point, local Jacobian, populations and boundary
trajectories can change. Input sensitivity bounds contain \(U\), so they
can change too. Keeping a conservative whole-box state-feedback bound
constant does not mean that the edited network has identical dynamics.

## 6. Synthetic teacher and contradictory anchors

For a teacher differing only in \(U,c\), exact teacher anchors satisfy
\(D=X\Theta_*\). Then

\[
 \widehat\Theta-\Theta_*
 =\lambda(X^TX+\lambda I)^{-1}(\Theta_0-\Theta_*).
 \tag{17}
\]

If \(X\) has full column rank,

\[
 \|\widehat\Theta-\Theta_*\|_F
 \le {\lambda\over\sigma_{\min}(X)^2+\lambda}
       \|\Theta_0-\Theta_*\|_F.
 \tag{18}
\]

The full-column-rank premise matters; unseen null-space parameter
components cannot be recovered from the anchors.

The qualification constructs 48 anchors from such a known teacher,
checks the drive inversion, compares the augmented solution to an
independent normal solve, checks (18), the rank-one formula and the
equilibrium-error bounds, and evaluates 32 additional synthetic contexts.
This is a known-family inverse-realization check. It is not evidence of
learning meaningful task targets or generalization to a real dataset.

Two identical \((s,u)\) anchors with different requested cost vectors
cannot both be realized by one deterministic contractive controller.
The qualification retains this contradictory case and its nonzero drive
residual instead of hiding it. The error bounds remain applicable; a large
bound is not a successful match.

Public neural VJP entry points are replaced by rejection sentinels in the
qualification. The realization itself makes no neural backward pass.
Scalar inverses, field evaluations, a linear solve, target construction
and verification still require computation.

## 7. Limits of the no-BP claim

The method performs an analytic edit to a restricted part of the network
body using externally supplied targets. It does not infer those targets
from supervised labels, reward, a downstream loss or multimodal data.

A complete training method would additionally need a way to choose useful
and jointly realizable targets, manage their consistency with evolving
population states, assess behavior away from the anchors and control
forgetting or other task tradeoffs. None follows just from (6).

The edit's reported solve window excludes synthetic target generation.
It is not a time-to-quality comparison with BP, and it is not evidence
that arbitrary network training has become one linear solve.
