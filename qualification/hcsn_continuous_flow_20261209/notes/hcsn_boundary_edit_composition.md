# Composition of supplied-boundary edits and a convex stationary-circuit domain

This note adds a composition result to
`hcsn_direct_edit_with_trainable_gains.md`. It is an exact-real mathematical
result. It has no new numerical experiment, dataset result or timing claim.
All financial shapes, local cost windows, reset/refractory constants and
active observation states are fixed. It covers stationary blocks and their
feedforward or stationary recurrent composition, not a time-dependent
population equation.

## 1. A uniform input sensitivity for an edited block

For neuron i, let its scalar local fixed point be

\[
 K_i=\kappa_i(z_i+g_{Ei}U_i(K_i)-g_{Ni}N_i(K_i)).
\]

The cost window is a compact subinterval of `(0,Kmax_i)`. Its active state
is strictly above every boundary in that window. Assume the local feedback
map is a contraction with constant at most `q_i<1`, uniformly over the
admissible gains and all scalar z. Let `L_i=(Khi_i-Klo_i)/4`. Its actual
fixed point, denoted k_i(z), obeys

\[
 |k_i(z)-k_i(\widetilde z)|
 \le \frac{L_i}{1-q_i}|z-\widetilde z|.
\]

Proof: subtract the two fixed-point equations, add and subtract the first
map evaluated at the second fixed point, and use the contraction and the
sigmoid Lipschitz bound. This argument does not differentiate an algorithm
for solving the local root.

Let the communicated scalar be `y_i=psi_i(k_i(z))`, where psi_i is the
physical boundary, a fixed affine normalization of that boundary, or
another specified Lipschitz readout of K. On the cost window let
`M_i=sup |psi_i'(K)|<infinity`. Then

\[
 |y_i(z)-y_i(\widetilde z)|\le D_i|z-\widetilde z|,
 \qquad D_i=\frac{M_iL_i}{1-q_i}.
\]

The physical-boundary derivative is finite on a strict compact window.
For the normalized trainable gains of the preceding note one may choose
the uniform value `q_i=qmax_i(1-epsilon_i)`. Thus D_i is fixed before editing
and does not depend on the eventually chosen admissible gains or weights.
For a general nonsmooth readout, M_i means its Lipschitz constant; a later
derivative claim still requires the readout to be differentiable at the
queried state. For a noninjective readout, supplied message targets must also
include a compatible cost K_i* with `psi_i(K_i*)=y_i*`. Physical boundaries
and nondegenerate affine normalizations are invertible on this cost window.

## 2. Approximate edits in a feedforward network

For a supplied internal target, define the scalar controller residual at
the target state and target upstream features as

\[
 r_i=w_i^T h_i^*+B_i u_i-z_i^*.
\]

Here z_i* is the finite inverse-sigmoid cost coordinate, and B_i contains
the target U and -N columns with the normalized-gain scales. The previously
proved one-cell result gives target-message error at most `D_i|r_i|`.

For a layer with upstream target-message error vector e_{l-1}, the actual
upstream features change the controller input by `W_l(h-h*)`. The triangle
inequality therefore gives the componentwise bound

\[
 e_l\le D_l|r_l|+D_l|W_l|e_{l-1},
\]

where D_l is the positive diagonal matrix of the per-cell constants. Absolute
values and inequalities in this formula are componentwise. It includes both
the target-fit error and upstream feature error; the one-cell bound alone
would omit the latter.

For infinity-norm bounds, put `a_l=||D_l|W_l|||_infinity` and
`d_l=||D_l|r_l|||_infinity`. Repeated substitution yields

\[
 \|e_L\|_\infty\le
 \left(\prod_{j=1}^L a_j\right)\|e_0\|_\infty
 +\sum_{k=1}^L\left(\prod_{j=k+1}^L a_j\right)d_k.
\]

An exact-compatible layerwise edit has r_l=0; with exact inputs it realizes
all supplied target messages. Approximate fits can amplify errors when the
products above are large. This is not an unconditional depth-stability claim.

## 3. A stationary recurrent circuit with a convex admissible edit domain

Let the vector of boundary messages obey

\[
 y_i=F_i(y;v)
   =\psi_i\big(k_i(W_i y+A_i v+\beta_i)\big),
\]

for a fixed external context v. Each F_i maps into its own compact boundary
interval, and its local U_i,N_i use the same fixed observation state as in
Section 1. Define the nonnegative matrix

\[
 B=D|W|.
\]

If rho(B)<1, a positive weighted infinity norm can make this circuit a
contraction. A directly enforceable sufficient condition fixes a vector
p>0 and 0<q_net<1 before editing and requires, row by row,

\[
 D_i\sum_j |W_{ij}|p_j\le q_{net}p_i.
\]

Then `||F(y)-F(y')||_{infinity,p} <= q_net ||y-y'||_{infinity,p}`,
where `||y||_{infinity,p}=max_i |y_i|/p_i`. The compact product domain is
invariant, so Banach's theorem gives a unique stationary circuit state for
every fixed external context. The implicit first-order network gradient
exists wherever the stated scalar/readout derivatives exist, because
`I-D_y F` is invertible; its inverse norm is at most `1/(1-q_net)` in this
same norm. This does not prove stability of a temporal density/reset system.
The implicit derivative here concerns the stationary network state for its
fixed edited parameters. It is not a claim that the constrained-QP minimizer
is everywhere differentiable as a function of the targets; active-set changes
can affect the latter map.

The row constraints are convex in W. With the gain triangles fixed, the
supplied-target ridge objective remains a strictly convex quadratic with
convex linear/absolute-value constraints. Introducing variables t_ij with
`t_ij >= W_ij`, `t_ij >= -W_ij` represents every row budget by linear
inequalities. A finite feasible solution exists (for example W=0 with any
interior admissible gain pair). Strict positive ridge gives a unique set of
original weight and gain coordinates; auxiliary t variables need not be
unique. Bias and external-input weights need not be constrained to establish
contraction with respect to y, though they remain regularized as specified.

The additional W constraints generally remove the special two-dimensional
Schur/three-edge algorithm. This is a convex QP, not a claim that a large
recurrent edit has a universal closed-form solution. Its target construction,
constraint handling, factorization and conditioning have real cost.

## 4. Global stationary target-error bound

Suppose a complete stationary internal target y* is supplied and compute
the edited controller residuals r at that target. The edited circuit obeys
`|F(y*)-y*| <= D|r|`. If y is its actual unique fixed point, then

\[
 |y-y^*|\le B|y-y^*|+D|r|.
\]

Because B is nonnegative and rho(B)<1, its Neumann series is nonnegative.
Iteration of the inequality and passage to the limit give

\[
 \boxed{|y-y^*|\le (I-B)^{-1}D|r|.}
\]

Under the declared row budgets this also gives

\[
 \|y-y^*\|_{\infty,p}\le
 \frac{\|D|r|\|_{\infty,p}}{1-q_{net}}.
\]

Exact compatible residuals realize the supplied complete stationary target.
The argument provides no way to infer that target from external task labels,
does not guarantee exact interpolation under a contraction budget, and does
not establish retention or task generalization. It makes the remaining
assumptions explicit while giving a checkable compositional boundary-error
bound and a convex sufficient domain for recurrent direct edits.
