# Finite-horizon supervised target inversion for one moving-implicit cell

This construction extends known-pair editing to a finite supervised sequence.
It concerns the endpoint implicit-Euler cell in
[the existing model](../fixed_upper_moving_implicit_edit_20261222/THEORY.md),
with the [margin/Risk decoder](../fixed_upper_geometry_20261222/THEORY.md).
It does not change the frozen RK4 or contraction profiles. Statements of exact
realization below are real-arithmetic theorems with explicit compatibility
conditions; the implementation uses numerical solves and actual free replay.

## 1. Fixed model, actual baseline, and supervised projection

Let the state be \(w_t=(x_t,v_t,b_t)\), the boundary box be
\([b_-,b_+]\), and the transmitted pair be
\(p_t=(x_t-b_t,P(x_t;b_t))\), a row vector. With fixed step \(h>0\), set

\[
q=e^{-\lambda_b h},\quad \beta=1-q>0,\quad
D_h=1+h\epsilon\gamma.
\]

Raw controls are \(r_t=(u_t,\ell_t)\); the physical target boundary is
\(\bar b_t=b_-+(b_+-b_-)\sigma(\ell_t)\). The mathematical step obeys

\[
\begin{aligned}
b_t&=q b_{t-1}+\beta\bar b_t,\\
v_t&=(v_{t-1}+h\epsilon x_t)/D_h,\\
x_t&=x_{t-1}+h[u_t-\kappa x_t-a_c c(x_t;b_t)-a_p P(x_t;b_t)-v_t].
\end{aligned} \tag{1}
\]

Assume the existing positive global root margin for this implicit step,
positive geometry inverse bound \(J_*\), and finite model parameters.
Fix inputs \(z_1,\ldots,z_T\), initial state \(w_0\), a deterministic feature
map \(f(z,w)\), and baseline shared weights \(\Theta_0\). First run the
actual recurrence, with raw control
\([f(z_t,w_{t-1}^0),1]\Theta_0\), to obtain \(w_t^0,p_t^0\).
The current pairs are observed from this rollout, not independently invented
anchor values. The optional implementation feature map has this same
`feature_fn(input_row, current_state)` convention.

The fixed affine task head is \(\widehat y_t=p_t A+a_0\), with
\(A\in\mathbb R^{2\times k}\). The code's head has three rows: margin,
Risk, and intercept. Let \(\omega_t\in\{0,1\}\) be a nonempty supervision
mask and let external goals be \(y_t\). Define

\[
R_t=y_t-(p_t^0A+a_0),\qquad
\Pi=A^+A,\qquad D_t=\omega_t R_tA^+,
\qquad p_t^\alpha=p_t^0+\alpha D_t. \tag{2}
\]

Here \(A^+\) is the Moore-Penrose inverse, so \(\Pi\) is the orthogonal
projector onto the row space of the head. For one common \(0<\alpha\le1\),
the desired pairs' masked squared loss has the exact identity

\[
L(\alpha)=\sum_t\omega_t\|y_t-(p_t^\alpha A+a_0)\|_2^2
=L(0)-\alpha(2-\alpha)E,\quad
E=\sum_t\omega_t\|R_t\Pi\|_2^2. \tag{3}
\]

This follows by the orthogonal decomposition
\(R_t=R_t\Pi+R_t(I-\Pi)\), applied separately at every selected time.
Strict descent requires \(E>0\). The component \(R_t(I-\Pi)\) cannot be
removed by changing this pair through the fixed head. If it is nonzero,
the full external target is outside that head's range. An exact-head-range
mode must reject it; a projected mode must disclose it. Even when that
component vanishes, \(\alpha<1\) makes a partial move, not an exact match
to the external goals. Singular-value thresholds are numerical decisions,
not exact symbolic rank tests.

For terminal loss choose only \(\omega_T=1\). This construction then holds
all earlier pairs fixed. That is an additional sufficient constraint, not
a characterization of every possible trajectory with improved terminal loss.

## 2. A causal plan for all states and controls

For each trial \(\alpha\), start again from the original \(w_0\). In time
order, call `prepare_targets(operator, planned_old_state, desired_pair)`
with one row, rather than applying it independently to baseline old states.
The equivalent mathematical construction is

\[
\begin{aligned}
(x_t^\alpha,b_t^\alpha)&=\Phi^{-1}(p_t^\alpha),\\
v_t^\alpha&=(v_{t-1}^\alpha+h\epsilon x_t^\alpha)/D_h,\\
\bar b_t^\alpha&=(b_t^\alpha-q b_{t-1}^\alpha)/\beta,\\
u_t^\alpha&=(x_t^\alpha-x_{t-1}^\alpha)/h+\kappa x_t^\alpha
 +a_c c(x_t^\alpha;b_t^\alpha)+a_p P(x_t^\alpha;b_t^\alpha)+v_t^\alpha,\\
\ell_t^\alpha&=\log\frac{\bar b_t^\alpha-b_-}{b_+-\bar b_t^\alpha}.
\end{aligned} \tag{4}
\]

Each step must satisfy the strict reachable interval

\[
q b_{t-1}^\alpha+\beta b_-<b_t^\alpha
 <q b_{t-1}^\alpha+\beta b_+. \tag{5}
\]

Equivalently, at the desired margin, the desired Risk must lie strictly
between the Risks at these two reachable boundaries. `prepare_targets`
checks this coordinate-space inequality before decoding, checks (5) again,
and checks a finite interior target and logit. A geometric pair that lies
inside the static boundary-box image can still violate (5).

Equations (4) then satisfy (1), and uniqueness of the implicit root makes
them its next state. Recovery \(v_t^\alpha\) is recursively determined;
it is not a third freely prescribed target. At \(\alpha=0\), this plan
recovers the actual baseline states and raw controls in exact arithmetic.
Every halving trial must rebuild the complete plan and its old states.

## 3. When a sufficiently small common step exists

Require every baseline physical target \(\bar b_t^0\) to be strictly inside
the boundary box. Finite exact-real logits imply this; a binary64 sigmoid
can saturate, so finite stored logits alone are not a numerical interior
test. With a valid initial boundary and \(T<\infty\), all baseline next
boundaries are interior. The decoder is continuous and nondegenerate even
at either spatial contact. Thus strict feasibility persists for a small
common positive \(\alpha\).

A constructive sufficient radius follows from the existing geometry bounds
\(\partial_b\widetilde P\ge J_*>0\) and
\(|\partial_m\widetilde P|\le S\), where
\(\widetilde P(m,b)=P(b+m;b)\). Define

\[
B_t=\frac{|D_{t,P}|+S|D_{t,m}|}{J_*},\quad B_0=0,\qquad
\delta_t^b=\min(b_t^0-b_-,b_+-b_t^0)>0,\quad
\delta_t^u=\min(\bar b_t^0-b_-,b_+-\bar b_t^0)>0.
\]

It suffices to choose \(\alpha>0\) such that, for every time,

\[
\alpha B_t<\delta_t^b,\qquad
\alpha(B_t+qB_{t-1})<\beta\delta_t^u. \tag{6}
\]

The first inequality puts the perturbed pair inside the decoder image:
its Risk gaps to the two image endpoints are bounded below by the baseline
boundary gaps times \(J_*\), minus
\(\alpha(|D_{t,P}|+S|D_{t,m}|)\). The geometry perturbation bound then gives
\(|b_t^\alpha-b_t^0|\le\alpha B_t\). Consequently

\[
|\bar b_t^\alpha-\bar b_t^0|
\le\alpha(B_t+qB_{t-1})/\beta<\delta_t^u,
\]

which proves strict control reachability. Ratios with zero denominator may
be omitted when selecting a radius. The minimum of the remaining positive
ratios over a finite horizon is positive. A common pair trust radius adds
\(\alpha\max_t\|D_t\|_2\le r\). Added drive or weight restrictions need
their own feasibility conditions. A fixed number of halvings can exhaust
its budget before reaching this radius; floating-point improvement may
also become unresolved. The mathematical existence result does not promise
that every numerical line search returns a candidate.

## 4. Shared affine controls: the separate compatibility condition

Recompute features at the **planned old states** and stack

\[
X_t^\alpha=[f(z_t,w_{t-1}^\alpha),1],\qquad
X^\alpha\in\mathbb R^{T\times d},\quad
U^\alpha=(r_t^\alpha)_{t=1}^T\in\mathbb R^{T\times2}.
\]

One set of shared affine weights realizes these controls exactly if and
only if

\[
X^\alpha\Theta_\alpha=U^\alpha,
\quad\text{equivalently}\quad
(I-X^\alpha(X^\alpha)^+)U^\alpha=0. \tag{7}
\]

Physical reachability in (6) does not imply (7). If (7) holds, a prior-centered
solution is
\(\Theta_\alpha=\Theta_0+(X^\alpha)^+
(U^\alpha-X^\alpha\Theta_0)\), with optional null-space terms.
Positive ridge regularization generally introduces a nonzero fit residual;
solving its normal equation is not an exact-realization proof.

For retained actions impose \(K(\Theta_\alpha-\Theta_0)=0\), let \(N\)
have orthonormal columns spanning \(\ker K\), and write
\(F^\alpha=U^\alpha-X^\alpha\Theta_0\). Exact compatibility becomes

\[
F^\alpha\in\operatorname{range}(X^\alpha N)
\quad\text{column by column},\qquad
\Delta\Theta=N(X^\alpha N)^+F^\alpha. \tag{8}
\]

Full row rank of \(X^\alpha N\) is sufficient for arbitrary controls on
these \(T\) rows, requiring \(T\le\dim\ker K\). Rank-deficient designs
can still fit particular compatible controls, but have no such guarantee.
If \(f\) is continuous near the baseline states and \(X^0N\) has full row
rank, that rank persists for small \(\alpha\). Since \(F^0=0\), the update
in (8) tends to zero, with
\(\|\Delta\Theta\|_F\le\|F^\alpha\|_F/
\sigma_{\min}(X^\alpha N)\). Under these stronger assumptions, sufficiently
small steps satisfy both physical reachability and any fixed positive
weight-update trust radius. Determinism alone does not imply this rank or
continuity result. Increasing horizon without increasing independent design
directions can remove this sufficient condition entirely.

## 5. Exact fitting implies a free rollout, including state-dependent features

Assume (7), the same initial state and inputs, and a fixed deterministic
feature function. Induct on time. The actual and planned old states agree
at time zero. If they agree at time \(t-1\), their recomputed feature rows
are identical; (7) then produces exactly \(r_t^\alpha\). Equations (4)
and uniqueness of (1) imply that the next actual state is \(w_t^\alpha\).
Thus every pair and supervised output is realized by the unforced free
rollout, and its loss obeys (3).

No teacher state is supplied during this rollout. A feature map may depend
on current state, but must be the same function in planning and replay.
Dependence on weights being edited, undeclared hidden memory, resampled
randomness, or changed preprocessing breaks this argument. Additional
memory must be included in the recursively matched state; fixed random
inputs can instead be part of the declared input sequence. Continuity is
unnecessary for this exact induction, but is required for the small-update
claim in Section 4 and for perturbation bounds.

With exact retained baseline action rows at every retained time and fixed
deterministic features, the same induction preserves that baseline rollout.
Finite sampled retained rows do not imply preservation on unseen trajectories.

## 6. Approximate fitting and an explicit failure of shared capacity

A small anchor-control residual is not an exact trajectory guarantee.
If the raw-control step has state and control Lipschitz constants \(L_w,L_r\)
and the feature map has constant \(L_f\) on the traversed neighborhood, let
\(\varepsilon_t=\|X_t^\alpha\widehat\Theta-r_t^\alpha\|\) and let \(e_t\)
be the actual state minus the planned state. Then

\[
\|e_t\|\le
(L_w+L_r L_f\|\widehat\Theta\|)\|e_{t-1}\|+L_r\varepsilon_t,
\qquad e_0=0. \tag{9}
\]

This can amplify errors over the whole horizon. There is no general
contraction assumption here. If the stacked supervised-output discrepancy from
the desired rollout has norm \(\eta\), its actual loss is at most
\(L(\alpha)+2\sqrt{L(\alpha)}\eta+\eta^2\); this only proves improvement
when the extra terms are smaller than the decrease in (3). Numerical root,
decoder, and arithmetic errors need inclusion as well. The implementation
therefore checks its numerical diagnostics and replays both old and new
weights freely from the original initial state before admission. Observed
replay decrease applies to that supplied task sequence, not generalization.

A concrete capacity failure already occurs at \(T=2\) with identical
constant feature rows and a terminal-only mask. Equation (2) fixes the
first pair, so (4) requires the original first raw control. A nonzero
terminal pair displacement requires a different second raw control, because
the old state is unchanged and the step plus pair decoder is injective in
its two controls. Identical feature rows with shared weights must produce
identical controls. Thus the whole plan can be strictly physically reachable
for every sufficiently small positive step while (7) fails for all those
steps. More halving does not supply the missing degree of freedom.

## 7. Scope and work

The result supplies external squared-loss targets for a complete finite
single-cell trajectory, and a conditional route from those targets to
shared affine control weights. It removes the need to prescribe desired
internal pairs manually for this fixed-head problem. It does not solve
general deep temporal credit assignment, arbitrary nonlinear heads or
losses, joint feature learning, or multimodal pretraining.

Planning needs the baseline rollout, time-ordered inverse geometry and
strict-reachability checks for every trial, feature reconstruction, linear
algebra for the shared fit, and actual candidate and retained replays.
No VJP or reverse differentiation is needed for these constructions, but
they still require computation, scalar root solves, and sufficient design
capacity. Absence of BP is not a training-time comparison against BP, SNNs,
or Transformers. Qualifications must report the sequence length, mask,
feature map, rank/compatibility and numerical residuals, actual loss, and
rejection cases alongside successful examples.
