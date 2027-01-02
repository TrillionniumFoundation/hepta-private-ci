# Conditional direct programming of implicit dual-value feedback

## The increment

This work compiles feedback into the hidden transition dynamics. It uses the
existing 26 active states plus two refractory states, the unchanged
Scharfetter–Gummel spatial rates, the exact implemented step/reset clock, and
the reset-consistent Call and event-value operators. A new, explicitly stated
implicit controller is used. It is not a claim that the original production
controller already has this architecture, or that its local price fields
are the global values of its future changing policy.

The data are complete probability laws, inputs and requested internal control
values. Obtaining those targets from raw text, audio or images remains a
separate learning problem. The experiment below generates them from a known
controller, making the result conditional system identification.

## 1. Operator and admissible feedback

For the complete active/refractory probability law `rho`, let `Cbar(u)` and
`Jbar(u)` be the normalized local value fields supplied by
`math_work/implicit_dual/controller.py`. They take values in `[0,1]`. This
normalization preserves the exact finite-chain values while making derivative
bounds and feedback units explicit. Define

\[
F_\theta(u;\rho,x)=U\tanh\left[
 \frac{v^T\bar x+w_C\rho C_{\!bar}(u)+w_J\rho J_{\!bar}(u)}U\right],
\qquad \bar x=(1,x^T)^T.
\]

The existing finite law supplies analytic bounds `H_C,H_J` for the infinity
norm of each field's control derivative. If

\[
\kappa_\theta=H_C|w_C|+H_J|w_J|<1,
\]

then `F_theta` maps `[-U,U]` into itself and is a contraction for **every**
complete probability law and input. Hence its fixed point is unique. The
bound is global over the declared scalar control domain, not an empirical
check of a finite derivative grid.

The qualification uses `dt=.025`, discount `.3`, `U=30`, and

\[
H_C=0.40871987179306896,\quad
H_J=0.411796794869992,
\quad K=\sup_u\|P'(u)\|_\infty
\le 0.003076923076923077.
\]

The upstream derivation and source hashes live alongside the controller.

## 2. Compile desired fixed points by linear algebra

For target controls `|u_n^*|<U`, complete laws `rho_n`, and inputs `x_n`, form

\[
A_n=[\bar x_n^T,\rho_n C_{\!bar}(u_n^*),
                 \rho_n J_{\!bar}(u_n^*)],\qquad
t_n=U\operatorname{atanh}(u_n^*/U).
\]

Then the target is a fixed point exactly when `A_n theta=t_n`. Compile by

\[
\min_\theta \tfrac12\|\theta-\theta_0\|_2^2,
\qquad A\theta=t,
\qquad H_C|w_C|+H_J|w_J|\le\kappa_{max}<1.
\]

For each of the four signs of `(w_C,w_J)`, the gain diamond becomes three
linear inequalities: two sign conditions and one weighted-sum condition.
There are eight possible active subsets. For each subset, the Euclidean
projection of `theta0` onto the target equalities plus active constraint
equalities is a linear least-squares calculation. Reject projections that
violate any constraint, then retain the smallest change. Thus there are at
most 32 linear systems; no numerical derivatives or optimizer iterations are
used by this compiler.

**Why the enumeration is complete.** The minimum of a strictly convex norm
over a nonempty closed polyhedron is its unique Euclidean projection. At the
optimal point, feasible directions within the active face have zero objective
derivative. Consequently the point is also the projection onto that face's
affine hull. That active set is enumerated. Every surviving candidate is
feasible, so choosing the minimum norm cannot do worse than the true optimum.
Taking the minimum across sign sectors covers the gain diamond.

The minimum change also permits a trust-ball check. If the resolved candidate
exceeds the specified change budget, it is refused. Unresolved rank,
inconsistent rows and incompatible feedback constraints do not become edited
parameters by clipping or changing the target.

### Floating-point handoff

Independent review found that allowing a numerical `kappa + tolerance` could
produce a candidate that the controller correctly refused at the exact same
requested budget. The corrected compiler solves a declared inner budget

`kappa_eff = max(0, kappa_requested - 64 eps_machine max(1,kappa_requested))`

and strictly checks that the resulting actual bound is at most the requested
budget. The returned metadata exposes both budgets. This is a fresh
constrained solve; gains are not clipped. The minimum-change statement in
floating-point operation refers to this reported inner problem within the
declared residual tolerances. The strict machine-arithmetic handoff check is
against the requested outer budget. Numerical refusal is not advertised as
a proof that the slightly larger outer problem is infeasible. Equality
residuals are still reported separately.

For requested `.79`, the inner budget is `.7899999999999858`. A boundary-active
candidate had actual bound `.789999999999986` and was accepted by a controller
whose requested budget was exactly `.79`. Its discrepancy from an independent
two-dimensional weighted-l1 projection was `4.44e-16`.

## 3. What closes the recurrent loop

Suppose a target trajectory contains `rho_t^*,x_t,u_t^*` and obeys the actual
forward transition `rho_(t+1)^*=rho_t^* P(u_t^*)`. If the initial law is shared
and every compiled row holds exactly, uniqueness of the implicit fixed point
gives the same control at time zero. The same kernel then gives the same next
law. Repeating this argument proves equality of the entire finite trajectory.
This is stronger than checking targets while feeding the candidate the
teacher's states: deployment must recompute its own state and values.

For nonzero row defects, let `e_t=||rho_t-rho_t^*||_1`, let
`epsilon_t=|A_t theta-t_t|`, and put `G=|w_C|+|w_J|`. Equal total mass and
normalized values in `[0,1]` imply

\[
| (\rho-\rho^*) f |\le
\tfrac12\operatorname{osc}(f)\|\rho-\rho^*\|_1,
\qquad \operatorname{osc}(w_CC_{bar}+w_JJ_{bar})\le G.
\]

Contraction and the tanh Lipschitz constant therefore give

\[
|u_t-u_t^*|\le
\frac{G}{2(1-\kappa_\theta)}e_t+
\frac{\epsilon_t}{1-\kappa_\theta},
\]

and stochasticity plus the kernel derivative bound give

\[
e_{t+1}\le e_t+K|u_t-u_t^*|
\le\left(1+\frac{KG}{2(1-\kappa_\theta)}\right)e_t
 +\frac{K\epsilon_t}{1-\kappa_\theta}.
\]

This is a finite-horizon error bound. Its multiplier can exceed one; local
implicit contraction does not prove that the recurrent state process is a
contraction over arbitrary horizons. A uniform-in-time retention theorem
would require an additional mixing or stability condition. Exact mass
equality is a theorem assumption; the numerical runs separately record mass
error and allow a stated roundoff allowance when checking the bound.

## 4. Executed realization

`validate_closed_loop_compiler.py` used three 18-step trajectories for the
five-parameter controller, then two 25-step trajectories with fresh inputs
and initial laws. Teacher propagation used the original banded forward
solver. Candidate propagation used an independently assembled dense
transition and dense Bellman/root evaluation. The candidate recomputed its
own law and local fields after every step.

| Quantity | Observed result |
|---|---:|
| Full state count | 28 |
| Compiled controller parameters | 5 |
| Supplied training rows / rank | 54 / 5 |
| Maximum target preactivation residual | 5.68434e-14 |
| Maximum parameter recovery error | 3.61200e-12 |
| Global contraction bound of compiled gains | 0.57466935897 |
| Largest autonomous control error, including new inputs | 1.24345e-14 |
| Largest autonomous state L1 error, including new inputs | 5.81690e-16 |
| Original controller's largest target-control error | 3.30129 |
| FP32 stored weights: largest control error | 9.39822e-9 |
| FP32 stored weights: largest final-state L1 error | 4.03381e-11 |
| Largest corresponding final-state L1 bound | 1.34065e-9 |

All three FP32 rollout bounds passed at every step. Incompatible gain targets,
excess change, conflicting target rows and saturated target controls were
refused. Full raw numerical results, source hashes and all candidate
parameters are retained in `closed_loop_results.json`.

This verifies conditional realization for an internal controller. It does
not measure language-model, multimodal, or task quality. It also does not
measure speed relative to BP: the separate matched fitting comparison records
that narrower question under the same internal supervision and domain.

## Reproduction

From this directory, with `../math_work/implicit_dual` available:

```sh
OPENBLAS_NUM_THREADS=1 python validate_closed_loop_compiler.py
OPENBLAS_NUM_THREADS=1 python compare_conditional_fitting.py
```

The declared protocol for the comparison is saved before its optimizers run.
All methods receive the same full laws, inputs, target controls, original
weights, gain domain, parameter-change budget and actual-control error gate.
The reference that uses the same analytic target transformation is included
so that computing closed-form target features is not unfairly withheld from
the gradient comparison. The implicit-MSE reference uses exact implicit
derivatives and reports every root and price evaluation.

## 5. Matched conditional fitting comparison

The fixed protocol uses the same 54 complete states, inputs and internal
target controls, initial parameters, gain budget, change budget of 10, and
actual-control error gate of `1e-6`. It allows at most 200 optimizer
iterations. Both gradient references receive the target-derived design and
an SVD coordinate preconditioner. Their initial parameter vector is unchanged.
The compiler minimizes parameter change subject to exact rows; the references
minimize squared residual. The success criterion is shared despite the
different optimization objectives.

| Method | Fitting time | Iterations / systems | Root solves during fitting | Final maximum control error | Total time after targets exist |
|---|---:|---:|---:|---:|---:|
| Direct constrained compiler | 0.00199 s | 32 linear systems | 0 | 1.07e-14 | 0.46470 s |
| Gradient on the same transformed target rows | 0.00250 s | 2 SLSQP iterations | 0 | 3.55e-14 | 0.46912 s |
| Gradient on actual implicit control MSE | 9.87882 s | 37 trust-region iterations | 1,242 | 5.48e-7 | 10.38257 s |

The total includes target-field reconstruction (54 price evaluations,
0.06309 s), fitting, any preconditioning and a separate final check (54
fixed-point solves, approximately 0.40–0.44 s). Shared generation of the supplied
teacher trajectories took 0.46258 s and is reported separately rather than
being hidden or attributed to one method. The implicit reference performed
23 objective/gradient evaluations and 8,531 price evaluations during fitting.
It terminated because its callback detected the declared error gate; SciPy's
generic `success=False` for callback termination is recorded alongside the
successful task gate, rather than overwritten.

The gain in this example is the analytic reformulation of a known-target
problem. A gradient solver given the same reformulation also reaches the
solution quickly. These observations support avoiding repeated implicit
solves when internal targets are supplied. They do not establish that direct
editing is generally faster than gradient methods, or that hidden targets
can be acquired without learning. Timings are a single small CPU execution;
the raw counts and protocol are the stronger reproducibility evidence.
