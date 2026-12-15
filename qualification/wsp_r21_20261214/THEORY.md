# Analytic editing within the actual parameter budget

This note separates an algebraic optimum, a permitted parameter image, and an
improvement on future observations. Its formulas do not infer any of those from
one of the others. The actual checkpoint/profile identities are in `checkpoint/`.

The norm inequalities below use exact real values, with decimal limits 0.005
and 0.0025 interpreted as the rationals 1/200 and 1/400. The frozen R21 WSP
serialization contract additionally enforces these limits by exact dyadic
integer comparison, then checks the actual trainer's F64 norm implementation.
The two acceptance sets are not asserted to coincide at floating-point rounding
boundaries. In particular, the geometric impossibility statements concern the
WSP family with this extra exact admission rule; they have not been extended to
every boundary point accepted by the trainer's floating-point check alone.
All four actual candidates passed both checks. See
[the precise budget scope](checkpoint/parent_budget/BUDGET_BOUNDARY_SCOPE.md).

## 1. The correct center of the edit constraint

Let `w_s` be the source effective output row and `w_p` the configured-parent
effective row. The output layer's relative row budget is the necessary constraint

`||w_new - w_p|| <= epsilon ||w_p||`, with `epsilon = 0.005`.

For an update `delta = w_new - w_s`, put `c = w_p - w_s` and
`r = epsilon ||w_p||`. The updates satisfying this layer constraint obey
`||delta-c|| <= r`.
Replacing this with a ball centered at zero changes the feasible set whenever
the current source differs from its parent. A solver can pass its own source-
centered budget while violating the actual profile, or reject a permitted move
back toward the parent.

### The full norm intersection

The actual trainer also enforces a **global relative limit of 0.0025**. Its
`norm_report` first obtains each complete merged effective matrix in F32, widens
it and the configured-parent reference to F64, then computes differences and
squared norms. The reference is captured after `restore_parent`; neither the
LoRA `BA` norm alone nor the latest source is the denominator or center.

For every adapted layer `l`, put

`q_l = ||W_parent,l||_F^2`, `d_l = ||W_new,l-W_parent,l||_F^2`.

The complete norm constraints are

`d_l <= 0.005^2 q_l` for every layer, and
`sum_l d_l <= 0.0025^2 sum_l q_l`.

The output row is the whole `scorer.3` matrix. When that row alone changes, let
`D_fixed^2` be the sum of all other layers' source-to-parent squared differences,
and `Q = sum_l q_l`. All other layers must already pass their own layer limits.
The remaining global squared budget is

`s = 0.0025^2 Q - D_fixed^2`.

If any fixed layer fails, or `s<0`, no output-row-only edit can satisfy the norm
profile. If `s>=0`, the full norm intersection reduces to the same parent-centered
ball with radius

`r_eff = min(0.005 ||w_p||, sqrt(s))`.

The optimization below uses this effective radius, written as `r`. If a study
checks only the 0.005 row constraint, it must report exactly that narrower scope;
it has not checked the complete norm profile. Tensor masks, dtype, frozen
coordinates and other Runtime requirements remain separate constraints. The
source implementation identities are recorded in `checkpoint/actual_profile.json`;
this algebra does not replace executing its norm report on the stored candidate.

For fixed observed activations and a predeclared squared target, solve

`min_delta 0.5 ||X delta - y||^2  subject to ||delta-c|| <= r`.

With `u=delta-c` and `b=y-Xc`, this is a Euclidean trust-region problem.
For `r=0`, the only feasible point is `u=0` (the parent output row); return it
directly. The finite positive multiplier argument below requires `r>0`. The
actual trainer rejects a zero parent norm, but a zero remaining global budget
can still create the zero-radius case.
If the minimum-norm unconstrained least-squares solution `u_0=X^+ b` has norm at
most `r`, it is an admissible minimizer. Otherwise a unique positive multiplier
`mu` satisfies

`u(mu) = (X^T X + mu I)^-1 X^T b`, `||u(mu)|| = r`.

For a thin SVD `X=U diag(s) V^T`,

`u(mu) = V diag(s/(s^2+mu)) U^T b`.

The squared norm is a sum of nonnegative terms
`s_i^2 (u_i^T b)^2 / (s_i^2+mu)^2`, strictly decreasing on a nonzero active
right-hand side. It tends to zero as `mu` tends to infinity; monotone root
finding supplies the boundary solution. The KKT equation and complementary
slackness prove global optimality for this fixed quadratic target, irrespective
of whether a gradient optimizer or direct factorization finds the solution.

This derivation does not require a training loop. It still uses labeled targets,
observed activations, a factorization and a scalar root solve. Those costs belong
in a fair comparison. If a gradient baseline is given the final multiplier from
the direct solve, it is a numerical equivalence check, not an independent
optimizer-selection experiment.

### Residual bound

Let `f(u)=0.5 ||Xu-b||^2` and `f*=min_{||v||<=r} f(v)`.
For any `mu>0`, a feasible approximate `u`, and residual
`e = X^T(Xu-b) + mu u`, strong convexity of the Lagrangian gives

`0 <= f(u)-f* <= ||e||^2/(2 mu) + (mu/2)(r^2-||u||^2)`.

The second term is required for an interior iterate. The derivation uses the
unconstrained minimum of `f(v)+(mu/2)(||v||^2-r^2)` as a dual lower bound. Numerical
reports must also account for how the residual, radius and factorization were
evaluated; ordinary binary64 evaluation is not outward-rounded interval arithmetic.

A second, generally looser bound valid also at `mu=0` is

`f(u)-f* <= ||e|| (r+||u||) + (mu/2)(r^2-||u||^2)`.

It follows directly from convexity of the Lagrangian and
`||v-u||<=r+||u||` for a feasible minimizer `v`. A solver that intentionally uses
an inset radius must use the **nominal** radius in a bound against the full-ball
optimum. A bound evaluated at the continuous direct solution does not certify
the optimality gap of the subsequently rounded F32 candidate; that candidate
has its own coordinates, residual and feasibility check.

### Physical LoRA realization

The actual final scorer has the real-arithmetic idealization
`w = w_base + B A`, with scalar nonzero `B`, one row `A`, and scale one. Holding
`B` fixed, a mathematical target row `w_target` is realizable in exact real
arithmetic by `A_new = (w_target-w_base)/B`. The shorter expression
`A_new = A_source + delta/B` is exact only when `delta` is measured from the
unrounded real row `w_base+B A_source`.

If `delta` is instead measured from the trainer's already rounded merged F32
source row `w_s`, the corresponding real formula includes the baseline correction:

`A_new = A_source + (delta + w_s - (w_base+B A_source))/B`.

Storing `A_new` in F32, multiplying the F32 factors and merging with the F32 base
introduce further rounding. The profile must therefore be checked again using
the actual implementation after writing and reading the exact candidate bytes.
The continuous trust-region optimum is not automatically the optimum over this
discrete set of stored candidates. Keeping the header and unselected coordinates
unchanged is necessary but does not establish a norm limit, quality or deployability.

For the rank-two first scorer, a different condition applies: the final adapter
operator `B_source A_source + Delta` must remain rank at most two. A rank-two
increment alone does not imply this condition. This rank condition allows both
factors to vary in real arithmetic. If `B_source` is held fixed, the stronger
realizability condition is `B_source B_source^+ Delta = Delta`; rank alone does
not guarantee an update can be implemented by changing `A` only.

## 2. What no permitted output-row edit can change

For one fixed encoded input, let `h_k` be the hidden vector used to score class
`k`; any fixed class-dependent offset is `b_k`. For a proposed source winner `k`
and competitor `j`, define

`d_kj = h_k-h_j`, `m_kj = w_p^T d_kj + b_k-b_j`.

Every row in the actual parent-centered ball has the real-affine margin bound

`logit_k-logit_j >= m_kj - r ||d_kj||`.

If this lower bound is strictly positive for every competitor, **no row in that
ball can change the winner** at that fixed representation. This is a sufficient
invariance condition by Cauchy-Schwarz. Failure of the condition means a change
has not been excluded; it does not prove one common edit can satisfy all inputs,
improve the label, or improve the downstream action and NDU.

The bound is about fixed hidden vectors and a mathematical affine readout.
Physical two-step LoRA inference, reductions and softmax use finite precision.
A diagnostic evaluated in binary64 without outward rounding must not be called
a proof covering every possible F32 execution. Replaying the actual candidate
with the actual LayerNorm boundary remains a separate check.

## 3. Protected analytic edits

For `W` of shape `m by d`, let protected columns `Kp` have shape `d by p`, target
columns `Kt` shape `d by t`, and desired residual `R` shape `m by t`. Put
`P=I-Kp Kp^+` and `A=P Kt`. The constraints

`Delta Kp=0`, `Delta Kt=R`

are feasible exactly when `R=R A^+ A`. Under that condition their minimum-
Frobenius-norm solution, without additional rank or norm constraints, is

`Delta=R A^+ P`.

Indeed the protection condition is equivalent to `Delta=Delta P`; the second
condition becomes `Delta A=R`. The usual minimum-norm solution of that matrix
equation yields the stated expression. This protects the named subspace; it
does not preserve unsampled circuitry or repair information lost by the encoder.

## 4. Finite native optimization is not statistical generalization

The frozen native controller searches `3^8=6561` policies. The exhaustive integer
enumeration and ranking stage finds its optimum within that finite class and the
stated integer constraints. This claim applies to the proposal at that stage.
The later independent F64 confirmation can replace it with WAIT without searching
for another candidate; the four-day validation can veto it as well. Such a retained
WAIT policy does not inherit global optimality for the original fit objective.
None of these finite optimization statements establishes a future distribution.

For scale only, suppose daily NDU observations were independent and identically
distributed, each in `[-4,4]`, and consider all policies under twelve fixed
latency/cost scenarios. The policy family here must include the complete frozen
mapping from an observation to a reward, including upstream representations,
belief construction and execution rules. If those are fitted or selected on the
same observations, counting only the final 6561 controller assignments is not
enough to justify this bound; independent representation data or an appropriate
larger class bound is needed. Under the stated fixed-family assumption,
Hoeffding's inequality and a union bound give, with
probability at least `1-alpha`, a simultaneous two-sided mean error at most

`8 sqrt(log(2*6561*12/alpha)/(2*n))`.

At `alpha=0.05` and `n=8` fitting days, this is approximately `7.74 bp`, too wide
to establish a positive population NDU even for the largest possible empirical
daily mean of 4. About 479 independent days would be required to bring this
particular conservative bound below 1 bp. This is not a sample-size requirement
for every possible method; stronger distributional assumptions, variance bounds
or a smaller predeclared policy family can change it.

Real market days need not be independent, stationary or identically distributed,
so the calculation is **not** a valid confidence interval asserted for the
actual data. The hourly-reset sum also has a different range and cannot reuse
the daily `[-4,4]` bound. The calculation illustrates why exact search on eight
days, however well implemented, is insufficient evidence for a broad future-
profit claim. Separate validation, untouched test data, clock/cost stress and
future observations remain empirical requirements.
