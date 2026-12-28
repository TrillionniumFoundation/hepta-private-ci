# From forced drive residual to free feature error

This note supplies the missing finite-horizon link between the drive regression
and the fixed-head realization bound. It analyzes the exact-arithmetic,
fixed-grid reflected scheme with the exact analytic fields. It changes no
frozen experiment and performs no numerical run. Floating-point field and
transition errors require the additional terms described below.

## 1. Comparison and scope

Fix a single input sequence, the unchanged lower four cells, and one upper
cell. The candidate edits only the registered upper32 coordinates. Therefore
the lower trajectories, all initial boundaries, and the initial population
laws coincide between the forced reference and the freely running candidate.
The four upper cells have no direct connections to each other in this profile;
the following argument can be applied separately to each upper cell.

Write the state as `(b,p)`, where `p` is the concatenated40 active and8 age
probabilities. Both laws belong to the probability simplex; escape is zero.
Let `(b_n^*,p_n^*)` be a feasible forced reference trajectory and let `d_n^*`
be the inverse-sigmoid drive that realizes its next boundary under the same
relaxation rule. Let `theta` be the candidate's **actually installed effective
coefficients**, including positive Call/Risk gains. Its drive residual on the
forced rows is

\[
r_n=d_\theta(b_n^*,p_n^*;\ell_n)-d_n^*
    =X_n^*\theta-d_n^*,
\tag{1}
\]

where `ell_n` denotes the common lower-cell message. In particular, the final
signed coefficient probe must be used in(1); the uncapped regression solution
is not interchangeable with the installed candidate.

Define

\[
B_n=|b_n-b_n^*|,\qquad E_n=\|p_n-p_n^*\|_1.
\tag{2}
\]

The argument needs feasible reference and free states throughout the finite
horizon. For the specified sigmoid controller, the registered boundary box and
step size give this domain invariance. A drive residual alone does not make an
arbitrary proposed reference feasible.

## 2. Explicit observation bounds

Use the exact fixed-length fields of the reflected profile. Put

\[
S=b_{\max}-b_{\min},\quad C_*=C(L)>0,\quad
\delta=e^{-r\tau},\quad m=1-\delta>0,\quad H_1=-h'(0)>0.
\]

Here `r` in these field constants is the discount rate, while `r_n` in(1) is a
drive residual. The Call weights in active bins are `C(y_j)/C_*`. In age bin
`j` they are

\[
\gamma_j(b)=\frac{w_j[I(b)+C(R-b)]-I(b)}{C_*},
\quad w_j=e^{-r(j+1/2)\Delta t},\quad I'(b)=Q/r.
\tag{3}
\]

Since `0<=C'(y)<=Q/r`, every `gamma_j` is nonincreasing, and

\[
F_C=\max\{1,\max_j|\gamma_j(b_{\min})|,
                  \max_j|\gamma_j(b_{\max})|\},\qquad
L_C=Q/(rC_*)
\tag{4}
\]

bound respectively the absolute Call weight and its boundary derivative.
The endpoint formula in(4) follows from monotonicity even when an age weight
is negative.

For Risk, write `psi=2h-h^2` and `a(b)=m/[1-delta*psi(R-b)]`.
All active and age Risk weights are between zero and one. The explicit
hitting solution has `h''>0`, `h'<=0`, and `0<h<=1`; hence
`|psi'|=2(1-h)|h'|<=2H_1`. Differentiating the active amplitude and the age
quantity `a*psi(R-b)` gives the common bound

\[
L_P=2H_1/m.
\tag{5}
\]

For example, `|(a*psi)'_b|=m|psi'|/[1-delta*psi]^2<=2H_1/m`,
and `|a'_b|<=2delta H_1/m`. Age discount factors only decrease these bounds.
The constants are deliberately conservative and depend only on fixed physics.
The exact gap interval may be used to obtain smaller, separately verified
constants, without changing the following proof.

For the two population observations `O_C` and `O_P`, splitting the difference
into a probability-vector change and a field-weight change gives

\[
|O_C(b,p)-O_C(b^*,p^*)|\le F_C E+L_C B,
\qquad
|O_P(b,p)-O_P(b^*,p^*)|\le E+L_P B.
\tag{6}
\]

This uses unit total mass and nonnegative probabilities. It is not an assumed
Lipschitz constant for the whole recurrent network.

## 3. Boundary and velocity errors

Let `k` be the candidate self-boundary coefficient and `g_C,g_P` its positive
gains. Bias and common lower inputs cancel when comparing the two drives at
the same candidate coefficients. Equations(1) and(6) imply

\[
|d_n-d_n^*|\le A B_n+G E_n+|r_n|,
\quad A=2|k|/S+g_C L_C+g_P L_P,
\quad G=g_C F_C+g_P.
\tag{7}
\]

Let `rho` denote boundary relaxation and assume `0<=Delta t*rho<=1`.
The update is

\[
b_{n+1}=(1-\Delta t\rho)b_n+
 \Delta t\rho[b_{\min}+S\sigma(d_n)].
\]

Because `sigma` is globally1/4-Lipschitz, define

\[
\alpha=1-\Delta t\rho+\Delta t\rho S A/4,\quad
\lambda=\Delta t\rho S G/4,\quad \eta=\Delta t\rho S/4.
\]

Then

\[
B_{n+1}\le\alpha B_n+\lambda E_n+\eta|r_n|.
\tag{8}
\]

For the velocity `v_n=rho[b_min+S sigma(d_n)-b_n]`, separately set

\[
a_v=\rho(1+SA/4),\quad g_v=\rho SG/4,\quad e_v=\rho S/4,
\]

so

\[
|v_n-v_n^*|\le a_v B_n+g_v E_n+e_v|r_n|.
\tag{9}
\]

The nonnegative coefficients permit componentwise propagation. No contraction
assumption or bound on the spectral radius of the feedback matrix is made.

## 4. Population-law error, including reset and reflection

For fixed admissible velocity `v` and next boundary `b'`, the48-state law is
a nonnegative column-stochastic matrix `T(v,b')`. This includes the exact age
queue, lower absorption into age, return of upper escape mass to the last
active bin, and reset release into the new boundary frame. Consequently
`||T x||_1<=||x||_1`.

Let `h` now denote spatial mesh width in the constants below, not the hitting
function of section2. Interior rates are `D/h^2 +/- (mu-v)/(2h)`. A column's
absolute derivative sum with respect to `v` is at most `Delta t/h`, including
the bottom and reflecting top columns. The lower kill rate and age shifts are
independent of `v`.

For the normalized cubic B-spline reset weights, exact arithmetic gives
partition sum one. Within a stencil with fractional coordinate `u in[0,1]`,
the sum of absolute derivatives with respect to `u` is
`1+2u-2u^2<=3/2`. The embedded weights join continuously across stencil
changes, so on the admissible reset interval they are globally Lipschitz with
constant `3/(2h)`. There is no clipped or truncated stencil in this interval.

Put

\[
c_v=\Delta t/h,\qquad c_b=3/(2h).
\]

The active columns depend on `v`; only the releasing age column depends on
`b'`. Thus, for unit reference mass, a useful direct estimate is

\[
E_{n+1}\le E_n+\max\{c_v|v_n-v_n^*|,\ c_b B_{n+1}\}.
\tag{10}
\]

Indeed, split `T p-T^*p^*=T(p-p^*)+(T-T^*)p^*` and use the maximum column
sum of `T-T^*`. This shows explicitly why probability conservation alone does
not eliminate sensitivity to moving reset coordinates.

A simpler linear bound follows by replacing the maximum with the sum. For
`u_n=(B_n,E_n)^T`, equations(8)-(10) give

\[
u_{n+1}\le M u_n+q|r_n|,
\quad
M=\begin{pmatrix}
\alpha&\lambda\\
c_v a_v+c_b\alpha&1+c_v g_v+c_b\lambda
\end{pmatrix},
\quad
q=\begin{pmatrix}\eta\\c_v e_v+c_b\eta\end{pmatrix}.
\tag{11}
\]

All entries are nonnegative. Since `u_0=0`, induction proves

\[
u_n\le\sum_{j=0}^{n-1}M^{n-1-j}q|r_j|.
\tag{12}
\]

The sharper nonnegative recursion using(10) is also valid. Each boundary
bound can be capped at `S` and each population bound at2, because these are
known distances between admissible states. Such caps may prevent an enormous
upper bound but do not by themselves imply a useful loss guarantee.

## 5. Feature realization and a sufficient loss condition

Let `Bbar_{i,n}` be any bound from(10)-(12) for upper cell `i`.
Its two readout-feature errors satisfy

\[
|e_{i,\rm mean}|\le\frac2{ST}\sum_{n=1}^{T}\bar B_{i,n},
\qquad |e_{i,\rm final}|\le\frac2S\bar B_{i,T}.
\tag{13}
\]

Taking the maximum of these eight quantities gives a feature infinity-norm
bound. Taking the square root of their squared sum gives a feature L2 bound.
The reference feature here is the feature of the forced trajectory itself.
If an artificial requested target differs from that feature, its difference
must be added, or the actual forced feature must be used as the target.

Combining(13) with a positive fixed-head target budget and the corresponding
strict radius in [DIRECT_REALIZATION_BOUND.md](DIRECT_REALIZATION_BOUND.md)
provides a finite-horizon sufficient condition for a free candidate to lower
CE. The separate correct-count requirement remains separate. This implication
is conditional on the measured residual meeting the bound; no such inequality
has been claimed or measured for the new cloud comparison here.

In particular, if every drive residual is exactly zero, then(12) gives
`B_n=E_n=0` throughout. The forced reference is realized by the free network.
This is a precise sufficient mechanism for weight compilation without a body
reverse pass. An arbitrary small unweighted regression objective is not the
same condition, and the finite-horizon amplification can be very large.

## 6. Consequences for future direct fitting

Within a fixed compact candidate coefficient box, replace `|k|,g_C,g_P` by
their box maxima. Then `M,q` can be fixed before solving for coefficients.
For example, each component of the terminal bound is a weighted sum of
absolute linear row residuals. Sufficient bounds for the mean feature follow
by summing the same nonnegative propagation weights.

This suggests minimizing horizon-weighted absolute residuals, or using
Cauchy-Schwarz to obtain conservative weighted quadratic surrogates, rather
than assuming the present unweighted drive fit directly minimizes feature
error. An absolute-residual epigraph formulation is convex for a fixed
reference and coefficient box; feasibility of the desired error budget still
depends on the available regression features. This note does not implement,
time, or claim success for that alternative controller.

The proof concerns the analytic real-arithmetic counterpart of the discrete
scheme. The native field evaluator has a tiny Taylor/expm1 switch discrepancy,
and actual arithmetic introduces further errors. If validated per-step
boundary and population errors are bounded by eps_b,n and eps_p,n, they can be
added to the corresponding nonnegative recursions, along with bounded field
evaluation errors in(7). No such roundoff enclosures are assumed here. Ordinary
binary64 checks remain numerical evidence, not an exact numerical implication.
