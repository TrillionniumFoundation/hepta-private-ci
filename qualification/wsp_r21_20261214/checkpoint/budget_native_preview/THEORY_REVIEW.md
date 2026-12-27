# Independent review of the analytic editing derivation

The subsequent actual experiment and the one-time native preview are now
complete; see [the evidence binding](README.md). A final scope review distinguishes
the additional exact WSP budget from the trainer's F64 boundary acceptance;
[BUDGET_BOUNDARY_SCOPE.md](../parent_budget/BUDGET_BOUNDARY_SCOPE.md) governs
that distinction. The real-algebra formulas below use the exact rational budget.

The core trust-region, residual-gap, margin and protected-subspace formulas are
correct under their stated real-arithmetic assumptions. The substantive changes
to [THEORY.md](../../THEORY.md) close missing scope and feasibility conditions;
they do not establish production admission or future model returns.

The reviewed pre-edit THEORY SHA-256 was
`38d46ee4a9cb6ffc2547890674736e600bcb9f77fd58f97136c19390811c100b`.
The actual trainer files were read locally and their hashes match the published
[profile audit](../actual_profile.json): `model.py`
`64bfa801f4d98c795f64d76fedea70c377b5b9225a26d73c426893e5338be29d`,
and `resident_model.py`
`5d4c0dc65fd5b765f4f01e949220854a352ef5cb2e984e5551d2470ec4f34cdb`.
No collector, stage gate, native controller or frozen Runtime file was changed.

## 1. Actual profile: row ball is necessary, not complete

The code captures `parent_effective` after restoring the configured parent.
`norm_report` constructs the full merged F32 matrix for each adapted layer,
widens candidate and parent to F64, subtracts them and sums squared entries.
The denominator therefore includes the complete parent effective matrices,
including their unedited base coordinates. A LoRA-only denominator would be wrong.

Writing `q_l=||W_parent,l||_F^2` and `d_l=||W_new,l-W_parent,l||_F^2`, it checks
both every `d_l <= 0.005^2 q_l` and `sum(d_l) <= 0.0025^2 sum(q_l)`.
If only the final output row changes, all other layers must already pass their
individual limits. Their fixed squared displacement consumes part of the global
budget. With `D_fixed^2=sum_{l!=output}d_l` and `Q=sum_l q_l`, the output radius is

`min(0.005 ||w_parent||, sqrt(0.0025^2 Q-D_fixed^2))`.

A negative radicand, or a fixed layer already exceeding its limit, makes this
restricted output-row edit infeasible. A zero radicand leaves only the parent
output row. This is the full norm intersection; the rest of the profile still
includes tensor masks, shapes, dtype and coordinate limits.

The synthetic example in `math_checks.json` has both layer-relative changes
below 0.005 but a global ratio of 0.0029154759, exceeding 0.0025. It demonstrates
why reporting the row check alone as a complete profile check would be false.
The actual candidate's three-layer values are to be supplied by the separate
neuron audit; the synthetic numbers are not substituted for them.

## 2. Trust-region solution and gap

With `c=w_parent-w_source`, `u=delta-c` and `b=y-Xc`, the objective becomes
`f(u)=||Xu-b||^2/2` on `||u||<=r`. For positive `r`, an infeasible unconstrained
minimum-norm solution implies `X^T b!=0`. Hence

`d/dmu ||u(mu)||^2 = -2 sum_i s_i^2 (U_i^T b)^2/(s_i^2+mu)^3 < 0`

for `mu>0`. Its endpoint values give exactly one positive multiplier at the
boundary. If `r=0`, the answer is directly `u=0`; the generic secular equation
need not have a finite multiplier. For example, `X=1,b=1` gives
`u(mu)=1/(1+mu)>0` for every finite nonnegative `mu`.

For any `mu>0`, define `L_mu(v)=f(v)+(mu/2)(||v||^2-r^2)`.
Its Hessian is `X^T X+mu I`, bounded below by `mu I`. Thus, with
`e=grad L_mu(u)`,

`inf_v L_mu(v) >= L_mu(u)-||e||^2/(2mu)`.

Weak duality gives `f*>=inf L_mu`, and a feasible `u` gives `f(u)>=f*`.
Combining them yields exactly the stated upper bound

`0 <= f(u)-f* <= ||e||^2/(2mu)+(mu/2)(r^2-||u||^2)`.

The interior slack term is essential. In the executable toy case `X=1,b=2,r=1`,
`u=0.5,mu=3` has zero stationarity residual but a primal gap of 0.625. Dropping
slack falsely gives zero; the correct bound is 1.125. Numerical residuals and
feasibility computed without directed rounding remain diagnostics, not interval
certificates of the stored candidate's exact optimality.

The diagnostic implementation uses the also valid, generally looser estimate
`||e|| (r+||u||)+(mu/2)(r^2-||u||^2)`. For a feasible optimizer `v`, convexity
gives `f(v)>=L_mu(u)+e^T(v-u)`; applying `||v-u||<=r+||u||` proves that estimate,
including when `mu=0`. The implementation uses the nominal radius, rather than
the inset working radius, for this term. Its reported value is a F64 estimate at
the continuous direct point, not a rigorous bound for the serialized candidate.

## 3. F32 realization and fixed-factor constraints

In real arithmetic and with scalar nonzero fixed `B`, the target output row is
realized by `A_new=(w_target-w_base)/B`. The abbreviated `A_source+delta/B` uses
the unrounded real `w_base+B A_source` as its baseline. If `delta` is measured
from the already merged F32 source row, a baseline correction is needed; the
revised note gives it explicitly. The synthetic check exhibits a nonzero real
target error without that correction and zero error with it.

This does not eliminate storage, multiplication or merge rounding. Actual
candidate bytes must be reloaded and checked by the real norm implementation.
The real continuous minimizer also need not minimize over the discrete F32
parameter images.

For a rank-two matrix adapter, `rank(BA+Delta)<=2` is necessary for the two-factor
realization. It is sufficient for some real factors of those dimensions when
both factors may vary. Holding `B` fixed requires `BB^+Delta=Delta` as well. The
toy example has rank-two increment and final operator but a unit component
outside the fixed column space of `B`; changing `A` alone cannot realize it.

## 4. Margin invariance and protected subspace

For fixed hidden vectors, `w=w_parent+v`, `||v||<=r` gives
`w^T d+b >= w_parent^T d+b-r||d||` by Cauchy-Schwarz. Strict positivity against
every competitor is sufficient to preserve that winner throughout the ball.
Zero requires attention to ties; a failed sufficient bound is not a certificate
of a useful common edit across samples. It applies only while the hidden vectors
and offsets stay fixed. The revised note retains the distinction between this
real-affine statement and physical two-step F32 inference.

For protection, `P=I-Kp Kp^+` is the orthogonal projector onto the complement of
the protected input span. The constraint `Delta Kp=0` is equivalent to
`Delta=Delta P`. With `A=P Kt`, the target equation is `Delta A=R`, feasible
exactly when `R=R A^+ A`. Its minimum-Frobenius solution `R A^+` already satisfies
protection because `A^+ P=A^+`. Thus the given `Delta=R A^+ P` is correct.
Additional null-space terms are orthogonal in the Frobenius inner product and
can only increase the norm. Rank, global budgets and stored-F32 realizability
are additional constraints and do not follow from this formula.

## 5. Finite optimality and Hoeffding

The integer enumeration and ranking stage has a finite optimization claim. Its
winner can subsequently fail the independent F64 confirmation, with WAIT retained
and no runner-up search. A validation veto can also retain WAIT. That retained
policy need not maximize the original fit objective. The revised statement names
the stage to which the optimality claim belongs.

The Hoeffding arithmetic is correct: the bound at eight days is
`7.736325849716211`, and the strict threshold for less than one is
`n>478.80590122389805`, hence 479 integer days. Independence across different
policies/scenarios is not needed for a union bound; independence and the relevant
sampling assumptions over days are needed. The counted family must include its
complete upstream representation and execution map, fixed independently of the
observations. Counting only 6561 final assignments does not cover representations
fitted on those same observations. This fixed-family condition is now explicit.

As already stated in the note, market dependence and nonstationarity invalidate
treating this illustration as an asserted confidence interval for the actual
data. The hourly-reset sum has a different range. Nothing in these calculations
turns a private parameter preview or a training objective into a profit claim.

## Reproduction and actual-candidate scope

`python -B math_checks.py` reproduces the scalar arithmetic and synthetic
counterexamples in `math_checks.json`. They are checks accompanying the derivation,
not a finite test suite offered as a universal proof.

The native preview is predeclared to use the **m=1** actual-budget candidate,
independently of reported quality or the m=4 outcome. Only one candidate application
and reversal will be performed with the previously qualified Runtime module.
The numerical profile report and preview receipt are separate evidence; neither
is a production authorization or a future-return result.
