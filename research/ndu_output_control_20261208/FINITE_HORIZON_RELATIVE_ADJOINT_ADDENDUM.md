# Relative adjoints and the support condition for actor scores

This appendix extends the finite-horizon control interface on its existing
finite model. It does not change the two-step neural qualification, its
registered source, preference, data, random streams, or execution protocol.
The original v1 mathematical source and result remain byte-exact dependencies.

## 1. Setup and the absolute adjoint

At a continuation node x=(t,s), fix the information structure and a feasible
policy. Let K_x(a,s') be its joint action/next-state probability kernel. The
registered recursion is

\[
q_x=\sum_{a,s'}\frac{K_x(a,s')}{U_{x'}},\qquad
U_x=i_x+\frac{\beta_x}{q_x},\qquad x'=(t+1,s').
\]

Assume finite horizon and finite state/action sets, U>0, i>=0, beta>=0, and
U_x>0 at every node. The boundary value is g_x>0 at STOP and at the terminal
time. Initial state x0 is fixed. The same derivation applies after including
an initial-state randomization as another explicit node; it must not be
silently averaged by a different preference operator.

For fixed local kernels and coefficients, the derivative of a continuation
value with respect to its child's value is

\[
W_x(a,s')=\frac{\beta_xK_x(a,s')}{q_x^2U_{x'}^2}.
\]

The reverse adjoint is lambda_x0=1 and
lambda_x'=sum_x,a lambda_x W_x(a,s'). There is no propagation out of a STOP
node. In general the row sum of W is not one, and lambda is not ordinary
physical visitation probability. The v1 source already verifies the absolute
adjoint against a separate forward Dual computation and gives a concrete
failure of substituting physical visitation weights.

## 2. A probability kernel after rescaling

Define the relative adjoint and the local continuation fraction by

\[
\eta_x=\frac{\lambda_xU_x}{U_{x0}},\qquad
\kappa_x=\frac{\beta_x}{q_xU_x}=1-\frac{i_x}{U_x},\qquad
\widetilde K_x(a,s')=\frac{K_x(a,s')}{q_xU_{x'}}.
\]

Every quantity is evaluated at the current parameter point. Since q_x is the
sum of K_x/U_x', the tilted kernel is normalized:

\[
\sum_{a,s'}\widetilde K_x(a,s')=1.
\]

Nonnegative i and beta imply 0<=kappa<=1. Substituting the absolute adjoint
gives the exact identity

\[
\begin{aligned}
\eta_{x'}
&=\sum_{x,a}\frac{\lambda_x\beta_xK_x(a,s')}{U_{x0}q_x^2U_{x'}}\\
&=\sum_{x,a}\eta_x\kappa_x\widetilde K_x(a,s').
\end{aligned}
\]

Thus eta is a subprobability mass transported by a *tilted* kernel, with
local killing fraction 1-kappa=i/U and absorption at STOP or terminal nodes.
This is an algebraic representation of the sensitivity, not the law under
which the physical Hepta trajectory was sampled.

Let M_t=sum_s eta_(t,s), including boundary nodes reached at that stage. Then

\[
M_t-M_{t+1}
=\sum_{x\in C_t}\eta_x\frac{i_x}{U_x}
 +\sum_{x\in B_t}\eta_x,
\]

where C_t are continuation nodes and B_t are STOP nodes. At the final time
every remaining node is a boundary. Since M_0=1, telescoping proves

\[
\boxed{\sum_{x\in C}\eta_x\frac{i_x}{U_x}
       +\sum_{x\in B}\eta_x=1.}
\]

Every term is nonnegative. A positive instant flow absorbs some relative
sensitivity locally; STOP absorbs all of the mass that reaches it. It would
be incorrect to propagate that STOP mass and count it again later.

If all continuation fractions satisfy kappa<=kappa_bar<1, then
M_(t+1)<=kappa_bar M_t and M_t<=kappa_bar^t. For example, if i>=i_min>0,
beta<=beta_max and every next value is at most M, the harmonic continuation
value is at most M and

\[
\kappa_x\le\frac{\beta_{\max}M}{i_{\min}+\beta_{\max}M}<1.
\]

If i=0, then kappa=1 whenever beta>0, even when beta<1. Discounting the
absolute value alone does not yield contraction of its logarithm. If beta=0
and i>0, kappa=0 and all relative mass is absorbed in the instant flow. These
two endpoints are checked explicitly in the v2 reference.

## 3. The normalized gradient

Let partial derivatives of i, beta and K denote their direct parameter
dependence at a fixed finite state. The downstream dependence of U is handled
by the adjoints. Division of the absolute-gradient identity by U_x0 yields

\[
\begin{aligned}
\nabla\log U_{x0}
={}&\sum_{x\in C}\eta_x
\left[
\frac{\nabla i_x}{U_x}
+\frac{\nabla\beta_x}{q_xU_x}
-\kappa_x\sum_{a,s'}\frac{\nabla K_x(a,s')}{q_xU_{x'}}
\right]\\
&+\sum_{x\in B}\eta_x\nabla\log g_x.
\end{aligned}
\]

This form remains valid at beta=0 and i=0 whenever the positive value and
ordinary differentiability assumptions hold. Writing log beta or log i at
zero would be invalid. When both coefficients are strictly positive, their
terms may instead be written (i/U) grad log i and kappa grad log beta.

For an actor parameter psi that affects only the action probabilities and
with K=pi_psi P, the score form, subject to the support condition below, is

\[
\boxed{\nabla_\psi\log U_{x0}
=-\sum_{x\in C}\eta_x\kappa_x
\mathbb E_{\widetilde K_x}[\nabla_\psi\log\pi_\psi(a\mid s)].}
\]

The coefficients eta and kappa are the adjoint weights evaluated at the
parameter point. They must not be differentiated again when implementing this
already differentiated expression. The correct physical-sampling estimator
also needs the factor converting K to Ktilde; omitting it changes the gradient.

The representation does not make q or Ktilde directly available for a native
generator. Conditional expectation estimation, independence of reciprocal
normalizers, and any required state derivatives remain separate gates. Nor
does bounded total eta mass prove finite score variance near a first-passage
boundary, critic C1 calibration, or tractability of an unlimited nested tree.

At a unique, positively separated Bellman action, the same formula applies
locally to the frozen optimal policy by the envelope argument. At ties it
need not be an ordinary gradient; the v1 tie counterexample remains in force.

## 4. Common support is an explicit hypothesis

The direct finite-sum formula uses grad K and does not require dividing by K.
The likelihood-ratio rewrite does. A sufficient actor condition is a fixed
finite support A_x such that pi_psi(a|s)>0 for every a in A_x throughout an
open parameter neighborhood, with all actions outside A_x identically zero.
For joint generator/actor scores, impose the corresponding condition on K or
use an independently valid mixed discrete/transport derivative instead.

A weaker condition sufficient for the first derivative at one point is that
every zero-mass atom has zero derivative in the permitted directions. Its
undefined log score can then be omitted with zero contribution. On an open
parameter domain, differentiability and nonnegativity already force a
zero-valued probability's ordinary gradient to vanish at a local minimum.
This conclusion does not cover one-sided directions on a parameter boundary.

For a concrete failure, take pi_p(1)=p, pi_p(0)=1-p with p in [0,1], and
reciprocal values X(0)=1, X(1)=1/2. At p=0,

\[
q(p)=1-p/2,\quad q'(0+)=-1/2,\quad
U(p)=\tfrac12+\frac1{2q(p)},\quad U'(0+)=1/4.
\]

Only action 0 is sampled at the boundary, and its log derivative is -1. A
positive-atom-only score estimator gives q'=-1 and hence U'=1/2, missing the
zero-mass atom's first-order contribution. Its score mean is -1, so subtracting
an arbitrary baseline is not valid either. The v2 reference records this
counterexample exactly. It also checks the valid contrast pi_theta(1)=theta^2
at theta=0, where the zero-mass atom has zero tangent and the first derivative
vanishes.

Mathematical softmax probabilities at finite logits have positive support.
Floating-point underflow to an exact zero is a separate numerical condition;
one must not silently declare the boundary counterexample impossible merely
because the intended mathematical policy used softmax. The current two-step
neural qualification freezes and does not call the actor, so this additional
condition governs the later dynamic-control interface rather than changing
that sealed study.

## 5. New exact verification and immutable v1 dependencies

The v2 reference imports the unchanged v1 finite model and validates its exact
source and original result hashes before and after the calculation. It checks
both the fixed stochastic actor and the fixed uniquely optimal Bellman policy:
every tilted row sums to one, eta=lambda*U/U0 at every node, total instant and
boundary absorption equals one, stage masses obey their kappa bound, and all
five log-gradient coordinates equal the independent forward Dual result.
It separately checks the actor score coordinate and the support/zero-flow
boundary cases above.

The command actually run was:

```bash
python -B finite_horizon_recursive_actor_adjoint_reference_v2.py \
  --output finite_horizon_recursive_actor_adjoint_results_v2.json
```

It passed with zero neural calls, zero random draws, zero optimizer updates
and no TRAIN, DEV or TEST use. This verifies the new identities on the already
registered finite model, rather than introducing another synthetic control
problem or claiming a new neural experiment.

The original v1 source remains
`c1562f43b4cc944f349eca1d9e4850afa78485e3793ed30015dafd247ff2b922`,
and its original result remains
`379824249fbe91a1434716612fe97e5284f10e0cfa916e7342b35962b8e30b21`.
The new v2 source is
`1f8226dbad3f934229aae7a9d65ec61d4b7aa146398fef69d64d527748b43c17`,
and the new result is
`db685b3334b07a11559c2cc9b00bbe6d027463e9e5594b0dce06a90d323fe606`.
