# Two algebraic readout results for the frozen HCSN study

Status: mathematical derivation and an unexecuted NumPy candidate.
No frozen experiment, candidate or evaluation source is changed here.
The associated range_constraints.py has not been executed or qualified.

These statements concern a linear head on fixed features. They do not prove
that two financial expectations close the neuron population dynamics, that
a hidden encoder can be learned without BP, or that the observed task
failures have been repaired.

## 1. Equal-label views imply a covariance penalty

Let z_ic be the augmented feature vector for latent example i and view c:
z_ic = (phi_ic, 1). The features may already include the frozen training
normalizer. Let theta = (w, b), so the predicted value is theta^T z_ic.
Assume for this first statement that all m views of example i have the
same target y_i. Define

\[
\bar z_i=\frac1m\sum_{c=1}^m z_{ic},
\qquad
C_i=\frac1m\sum_{c=1}^m
 (z_{ic}-\bar z_i)(z_{ic}-\bar z_i)^\top.
\]

Then, for every theta and every i,

\[
\frac1m\sum_c(\theta^\top z_{ic}-y_i)^2
 =
(\theta^\top\bar z_i-y_i)^2+\theta^\top C_i\theta.
\]

Proof: write z_ic = bar z_i + d_ic. Expanding the square gives a mean-feature
residual, a cross term proportional to sum_c d_ic, and the squared
projection on d_ic. The cross term vanishes because sum_c d_ic=0. The final
term is exactly theta^T C_i theta. No probabilistic independence assumption
is needed for this finite-sample identity.

After averaging over examples and adding the usual ridge penalty,

\[
L(\theta)=\frac1n\sum_i(\theta^\top\bar z_i-y_i)^2
 +\theta^\top\bar C\theta+\lambda\|w\|_2^2,
\qquad
\bar C=\frac1n\sum_i C_i.
\]

Thus equal-label view augmentation is exactly an average-feature fit plus
a quadratic penalty on predictions that vary across those views. It does
not merely increase the number of independent labels. Each C_i is positive
semidefinite. Its nullspace consists of head directions whose predictions
are identical across the observed views of each latent example.

This explains a mechanism by which training with timing, noise and internal
clock views can suppress sensitivity in the directions those views reveal.
It does not guarantee invariance on a new example, a new internal dt or a
feature perturbation outside that observed variation. It also does not
guarantee low task error: a constant head may be perfectly invariant while
discarding the message.

### 1.1 The amplitude view must not be treated as equal-label

The frozen robustness follow-up has six views. Five have target y_i, while
the amplitude view has target 1.5*y_i. Consequently the equal-label formula
cannot be applied directly to all six original z_ic as if all targets
were y_i. One valid presentation keeps the five equal-label views together
and adds the amplitude loss as a separate term.

There is also an exact weighted identity for the actual six-view objective.
Let a_c=1 for the five unchanged-target views and a_c=1.5 for amplitude.
Define

\[
g_{ic}=z_{ic}/a_c,\qquad
A=\sum_c a_c^2,\qquad
q_c=a_c^2/A,
\]
\[
\bar g_i=\sum_c q_cg_{ic},\qquad
C_i^{(q)}=\sum_c q_c(g_{ic}-\bar g_i)(g_{ic}-\bar g_i)^\top.
\]

Dividing the *entire augmented vector*, including its intercept coordinate,
by a_c is necessary. For every theta,

\[
\frac1m\sum_c(\theta^\top z_{ic}-a_cy_i)^2
=
\frac{A}{m}
\left[
 (\theta^\top\bar g_i-y_i)^2+
 \theta^\top C_i^{(q)}\theta
\right].
\]

Proof: each original residual is a_c times
theta^T g_ic-y_i. Apply the same expansion with weights q_c, whose sum is
one and whose centered deviations sum to zero.

For this exact six-view design, A=5+1.5^2=29/4 and A/m=29/24. Each
unchanged-target view has weight 4/29 and amplitude has weight 9/29.
This is a mathematical re-expression of the declared raw-MSE objective;
it does not change the training procedure or silently replace it with
an equally weighted normalized-MSE objective.

The actual protocol fits eight ordinary ridge objectives and chooses among
them by worst validation-condition NMSE. The identity above concerns the
training objective. Validation selection does not make those fits an
analytic minimax solver.

### 1.2 Arithmetic qualification

These identities hold exactly over real arithmetic applied to the stored
feature numbers. The actual experiment standardizes and predicts in FP32,
so bitwise predictions include rounding at normalization and the dot
product. The identity describes the intended linear-head loss and its
mechanism, not an assertion that two differently ordered FP32 reductions
must return identical bits.

## 2. Exact range of a linear head on a product of simplexes

Cell j has a probability state p_j in a simplex of dimension n_j:

\[
p_{js}\ge0,\qquad\sum_s p_{js}=1.
\]

Its feature table is G_j in R^(n_j by d_j), giving
f_j = G_j^T p_j. The concatenated feature is f. Let the stored training
mean and positive scale be mu and s, and the head be

\[
\hat y=w^\top((f-\mu)/s)+b.
\]

Define the raw-feature coefficient v=w/s and effective intercept
beta=b-mu^T v. Partition v into its cell blocks v_j and write

\[
a_j=G_jv_j.
\]

Then

\[
\hat y=\beta+\sum_j a_j^\top p_j.
\]

A linear functional on a simplex attains its maximum and minimum at a
vertex. Therefore, over the full product of cell simplexes,

\[
\boxed{
\min\hat y=\beta+\sum_j\min_s a_{js},
\qquad
\max\hat y=\beta+\sum_j\max_s a_{js}.
}
\]

These values are exact, not merely norm bounds. Choosing each p_j as a
point mass on an independently minimizing or maximizing state gives
witnesses attaining them.

The physical recurrence may reach only a subset of this product. Hence
the formula is exact for the stated full mathematical state domain and
may be conservative for actual reachable trajectories. Recurrent coupling
does not invalidate it as a sufficient bound on that smaller domain.

### 2.1 A convex QP that enforces a specified range

Introduce two scalar auxiliaries ell_j and u_j for each cell and require

\[
\ell_j\le a_{js}\le u_j\quad\text{for every cell and state},
\]
\[
\beta+\sum_j\ell_j\ge L,\qquad
\beta+\sum_j u_j\le U.
\]

All these inequalities are linear in w,b,ell,u because mu, s and G_j are
fixed. They are necessary and sufficient for the full-domain range to lie
inside [L,U]: if the exact range is admissible, choose ell_j=min_s a_js
and u_j=max_s a_js; the converse follows immediately from the inequalities.

One may consequently minimize the same empirical squared-error-plus-ridge
objective subject to these constraints. It is a convex quadratic program
in the head and auxiliaries. A constant output within [L,U] is feasible.
With a positive ridge coefficient on all nonintercept head coefficients
and at least one training example, the head objective is strictly convex,
so the fitted head is unique even if some auxiliary values are not.

This is a proposed head-fitting method, not an experiment already run.
It requires a QP solver or an equivalent constrained method. An unknown
active set cannot be advertised as one ordinary unconstrained ridge
formula or as zero optimization work.

For this particular toy task, [L,U]=[-1.5,1.5] contains the true target
support of every declared view. This interval has no universal semantic
meaning for a multimodal model. In ideal arithmetic it gives pointwise
squared error at most 9 whenever the target also lies in that interval.
That finite guarantee prevents extreme output excursions; it does not
imply a useful MSE, superiority to the zero predictor, or successful
message recall.

Because the constraints are imposed during head fitting, runtime inference
remains the same affine map. No output clipping or step function is added.
The dependence of the constrained optimum on training data can nevertheless
change at active-set boundaries; this is a separate issue from differentiable
inference with the resulting fixed head.

### 2.2 State size and clocks

With eight cells and 24 total final features, the head has 25 scalar
coefficients. The simplex formulation adds 16 cell-range auxiliaries,
giving 41 optimization variables. It uses two inequalities per table row,
plus two global inequalities. Duplicate refractory feature rows can be
removed without changing the domain range.

For the inspected HCSN feature construction, changing the refractory
queue length duplicates the same refractory observation row; the 26 active
rows remain unchanged. Thus the same head range constraints can cover all
those queue lengths, provided the actual table values and normalizer are
unchanged and each cell remains a normalized nonnegative probability law.
This does not make the clock-dependent trajectories or their predictions
equal.

## 3. Tanh comparison: exact hypercube range

For a tanh cell whose state h_j lies in [-1,1]^(n_j), with the same linear
feature relation f_j=G_j^T h_j, the corresponding exact full-hypercube range is

\[
\boxed{
\min\hat y=\beta-\sum_j\|G_jv_j\|_1,
\qquad
\max\hat y=\beta+\sum_j\|G_jv_j\|_1.
}
\]

Choose each state coordinate to have the opposite or same sign as its
coefficient to attain the two extrema. This uses the full hypercube;
reachability under the particular recurrence can again be more restrictive.

For a convex formulation introduce t_js with

\[
t_{js}\ge a_{js},\qquad t_{js}\ge-a_{js},
\]
\[
\beta+\sum_{j,s}t_{js}\le U,\qquad
-\beta+\sum_{j,s}t_{js}\le-L.
\]

These linear inequalities express the L1 constraints exactly. Applying
suitable domain constraints to both probability and tanh arms avoids
giving only one architecture a range safeguard while describing the
comparison as otherwise matched. The different state-domain geometry and
constraint counts should still be reported.

## 4. What a numerical certificate would need

The accompanying candidate provides ideal-range computations and linear
inequality matrices, but has not been run. It evaluates bounds in FP64
using the supplied stored constants. It is not interval arithmetic and
does not yet certify an actual FP32 implementation.

A hardware-level claim additionally needs a bound on floating-point
normalization/dot-product error and on deviations from the stated state
domain. For example, probability mass drift changes the unit-simplex
assumption, and a negative-state tolerance is not exact nonnegativity.
One should either account for those deviations with outward margins or
state explicitly that the certificate covers the ideal operator only.

Before any experiment, verify the code against hand-constructed simplex
vertices, tanh sign witnesses, feasible constant heads, and intentional
range violations; then check the QP's constraints and numerical residuals
without silently renormalizing a model state. Any eventual accuracy result
must use a new predeclared training/validation/evaluation protocol. These
derivations do not revise or close the original timing/noise/clock failure.
