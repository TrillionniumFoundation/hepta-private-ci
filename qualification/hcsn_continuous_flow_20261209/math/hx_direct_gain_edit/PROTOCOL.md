# Direct controller and gain editing: pre-execution protocol v1

No candidate QP, independent QP oracle, controller fit or fixed-point experiment
has been executed when this protocol is first written. All inputs, objectives,
cases and gates below are fixed before source review and execution.

## Scope and objective

The supplied data are external features, active observation states and desired
internal neural thresholds. They are not final task labels. The financial
generator, reset, delay and cost window remain fixed. The edited parameters
are every linear controller coefficient, its constant term, and the two
normalized feedback gains u_E/u_N. The runtime interface here uses normalized
u directly. Finite raw softmax coordinates are exported and their roundtrip is
checked, but no unfrozen Torch/network adapter is used.

With H including a constant column, solve exactly the stated ridge problem

    min 0.5 ||H w + B u - z||^2 + lambda/2 (||w||^2 + ||u||^2),
    u_E >= epsilon, u_N >= epsilon, u_E+u_N <= 1-epsilon.

Set epsilon=1/16 and q_max=3/4. The constant column and normalized gains are
penalized. There is no regularization on raw gain logits, no CE objective and
no gradient-based optimizer in the candidate. Positive lambda is never changed
after results and need not yield exact target interpolation.

## Candidate finite solver

Factor A=H^T H+lambda I once. Reuse its solves to construct
S=B^T(B-H A^-1 H^T B)+lambda I and
t=B^T(z-H A^-1 H^T z), then recover w(u)=A^-1 H^T(z-Bu).
Do not form an inverse or a dense sample-by-sample projection matrix. S is
symmetrized for floating-point roundoff; no diagonal jitter is permitted.

Evaluate the feasible unconstrained two-variable solution and the exact
one-dimensional minimizer on each of the three closed triangle edges. Edge
segment clipping is part of constrained quadratic minimization, not a repair
of financial values. Endpoints include the three vertices. Evaluate the full
original objective, including both ridge terms, for every feasible candidate
and choose its minimum with a fixed candidate order for numerical ties.

Epsilon and the three vertices are exactly representable in binary64. On the
sum edge, form the smaller component by subtracting the larger from the
exact cap, using Sterbenz's exact-subtraction range; retain any ULP adjustment
needed to express the point. Check feasibility of the returned binary floats
with exact rational comparisons. A near-feasible outside free point is not
admitted merely by a loose floating tolerance. No solver or source parameter
is selected from qualification results.

## Independent full KKT oracle

The oracle imports neither the candidate solver nor its reduced matrices.
At 80 and 110 decimal digits it independently forms the full joint Hessian
[H B]^T[H B]+lambda I and the three inequality rows. It enumerates the empty
active set, each single active constraint and each pair, solving each full
KKT linear system. Retain every primal/dual feasible candidate and its full
objective. The reference minimizer is selected by the original objective.
Primal/dual feasibility and KKT residuals at these precisions use a fixed
1e-60 arithmetic tolerance; this is not an interval enclosure.

All matrices, targets, lambda and epsilon are interpreted as the exact binary
float inputs actually passed to the candidate. The high-precision solver
must not import the candidate's S, t, solution, multipliers or active set.

## Fixed finite QP geometry roster

The fixed six-row basis is

    h  = [-1,-1,0,0,1,1],   one=[1,1,1,1,1,1],
    bE = [1,-1,0,0,1,-1],   bN =[1,1,-2,-2,1,1].

These columns are mutually orthogonal, with squared norms 4,6,4,12. For
seven geometry cases take H=[h,one], B=[bE,bN], lambda=1/4 and desired
unconstrained w=(3/8,-1/4). Build z from the explicit ridge-adjusted column
coefficients in `ROSTER.json`, not by calling the candidate. The seven fixed
unconstrained gain points exercise the interior, each of three edges and
each of three vertices. Their expected active sets are declared in the roster.

One additional case takes H=[h,2h,one], lambda=.01, the same B and an interior
gain target. It checks the positive-ridge construction with rank-deficient H.
This gives eight independent finite QP cases. No case may be removed or
reclassified after its result.

## Frozen physical cell and analytic domain bounds

Use the `baseline` configuration and financial parameters from the frozen
`../hx_cost_boundary/cases.json`, and its unchanged `FrozenCostCell`.
The registered stationary cost window is the image of
c in [-.016,-.004]. The wider interval [-.018,-.002] is used only for
domain bounds; both lie strictly inside the frozen span .02. Active x is
restricted to [.03,.13], with declared positive active gap at least .03.
The original financial boundary and cash flow do not change during an edit.

On this negative-threshold interval the frozen particular solution gives

    Q(c)=(1+gamma)b0 exp(c)+eta(eta+gamma)Bplus exp(eta*c).

Let cl=-.018 and ch=-.002. Compute

    q_raw=(1+gamma)b0 exp(cl)
          + min(eta(eta+gamma)Bplus,0) exp(eta*ch),
    Q_min=q_raw/2,
    rho_min=1-exp(-r*tau-gamma*(a-ch)),
    N_max=2 exp(-gamma*(.03-ch))/rho_min,
    M_N=2 gamma^2 N_max/(rho_min^2 Q_min),
    M_b=2 b0 exp(ch) gamma/(rho_min Q_min).

Require q_raw>0 and rho_min>0 before constructing gains. These are analytic
one-sided bounds over the padded interval, not extrema inferred from a grid.
The additional factors two provide a fixed numerical margin. Independently
use the unchanged 80-digit `CostOracle` to check q_raw positivity, the padded
cost-window inclusion, Q_min below the exact q_raw, and each final N_max,
M_N and M_b above its corresponding analytic high-precision upper bound.
The float64 rho_min is a positive intermediate approximation, not a claimed
outward-rounded lower bound; its roundoff is covered by the explicit checks
of the final bounds. Do not
move the interval if any bound fails. A high-precision numerical comparison
is not an interval proof of its transcendental evaluation.

For admitted u, g_E=q_max*u_E/(L_kappa*N_max) and
g_N=q_max*u_N/(L_kappa*M_N), with L_kappa=(K_h-K_l)/4. Hence the declared
uniform contraction factor is q_bar=q_max*(1-epsilon)=.703125<1.
The actual controller stores binary64 K_l, Delta_K, w, g_E and g_N. Both
the candidate and the independent physical oracle use these same binary
constants; the oracle does not silently replace them by ideal normalized
gains. Compute q_materialized=L_kappa*(g_E*N_max+g_N*M_N) independently
at 80 digits from those exact binary values, require
q_materialized<=q_bar+1e-12, and set

    q_safe=nextafter(max(q_bar,float(q_materialized)), +infinity).

Verify q_safe>=q_materialized and q_safe<1. Use q_safe in all subsequent
error bounds. This is an outward numerical safeguard on the fixed analytical
bound, never a smaller contraction factor estimated from sampled slopes.

## Four actual controller-edit cases

Two six-record data sets in `ROSTER.json` directly supply threshold lists,
feature rows and active states. No teacher, final label or fitted hidden
target generator is used to produce these threshold lists. Convert each
supplied c_target to K_target with the frozen cost curve, and obtain U/N at
that cost by calling the actual frozen stationary cell. Form the target logit
and the two B columns with the prescribed normalizations and negative risk
column. The targets must stay strictly inside the fixed cost window.

For each data set use lambda=.01 and lambda=.25, giving four edits and
24 actual edited fixed points. The full QP for each edit is independently
compared with the same 80/110-digit KKT oracle. Gains are optimized jointly
with every w coefficient; they are not held at their initial values.

For each edited record solve K=G(K) on [K_l,K_h] with bracketed Brent solving
(xtol=5e-13, rtol=4*float64 epsilon, maxiter=128). Every G evaluation calls the
unchanged `FrozenCostCell.stationary`, with no stop-gradient or frozen target
substitution at an edited K. Record iterations, calls, actual field values,
parameters, objective and target errors. Root solving and target construction
remain real computational costs; zero BP is not zero computation.

### Exact-model and numerical error accounting

The numerical inverse and pricing implementation are not asserted to be
the exact analytical contraction. All true-model quantities below use the
unchanged independent 80-digit CostOracle, with the actual binary controller
constants. Let K_star=K_MP(c_target), z_star=logit((K_star-K_l)/Delta_K).
At that supplied threshold compute independent U_star,N_star and

    e_design=H_s w+B_s u-z_design,
    e_true=H_s w+g_E U_star-g_N N_star-z_star,
    delta_e=e_true-e_design.

Here e_design is evaluated at 80 digits from the exact binary saved design
and solution. delta_e includes target inverse, pricing, design arithmetic,
gain materialization and logit discrepancies; it is not discarded.

Let the numerical outer solve return K_hat and the frozen inner inverse
return c_ret, physical B_ret and its actual state values. Set

    K_eff=K_MP(c_ret),
    eps_ret=abs(K_eff-K_hat),
    eps_forward=abs(T_MP(K_eff)-G_num(K_hat)),
    r_fp=abs(K_hat-G_num(K_hat)),
    eps_boundary=abs(B_ret-b0_MP*exp(c_ret)),
    E_cost=[L_kappa*(abs(e_design)+abs(delta_e))
            +eps_ret+eps_forward+r_fp]/(1-q_safe).

T_MP uses independent U/N at c_ret and exactly the binary controller
constants; G_num is the actual numerical controller evaluation at K_hat.
Require K_star,K_hat,K_eff and the exact edited fixed point to belong to
the same verified wide cost domain, with all observations active. Check

    abs(K_hat-K_star)<=E_cost,
    abs(K_eff-K_star)<=E_cost,
    abs(B_ret-b0_MP*exp(c_target))<=M_b*E_cost+eps_boundary.

For K_eff the eps_ret coefficient one follows from its exact-model fixed-
point residual. A separate triangle argument for K_hat gives the tighter
coefficient q_safe, so the displayed common coefficient one is conservative
for both. This derivation neither assumes G_num is a contraction nor omits
inner inverse or price errors. The accompanying THEORY.md gives the steps.

Independently solve the true edited fixed point in threshold coordinates
on the fixed padded interval by 80-digit bracketed bisection (maximum 256
iterations, scaled residual target 1e-60, final gate 1e-55). No candidate
solution, initial guess, reduced QP matrix or numeric fixed-point iterate
is used for this bracket. The upper/lower signs follow from inclusion of
the narrow binary sigmoid cost window in the padded exact cost domain.
Cache only each unchanged MP E(x), avoiding redundant positive-price work;
all K(c), derivative(c), U(c,x), N(c,x) and controller evaluations remain
independent high-precision calculations. Retain all 24 oracle root receipts.
Check the numerical solution against this reference and check the true-
model target bound L_kappa*abs(e_true)/(1-q_safe), allowing the explicitly
saved oracle root residual divided by 1-q_safe. Positive ridge can leave
nonzero target error even when both solvers are correct.

## Frozen gates

- Candidate parameter error versus 80-digit QP optimum, max component error
  divided by 1+abs(reference), <=2e-10.
- Full objective error divided by 1+abs(reference objective), <=2e-11.
- 80/110-digit QP parameter/objective agreement and high-precision KKT
  residual <=1e-60 in the corresponding scaled metrics.
- Candidate full KKT stationarity, scaled by
  1+||D^T z||_inf+||D^T D+lambda I||_inf*||theta||_inf, <=5e-10;
  complementarity scaled by 1+abs(reference objective), <=2e-10.
- Exact-rational triangle feasibility for candidate binary floats; finite
  raw gain logits; softmax roundtrip max absolute error <=5e-15.
- Declared geometry active set equals the independent KKT reference active
  set. Every edge/vertex is retained, including duplicate endpoint candidates.
- All domain-bounds/inclusion inequalities above hold with their required
  signs; every target and returned point remains on the registered active branch.
- Target inverse threshold error <=2e-12; normalized final fixed-point
  residual <=2e-12 using scale 1+abs(K_returned)+(K_h-K_l).
- Numerical outer cost versus the independent edited fixed point, divided
  by 1+abs(K_oracle)+Delta_K, <=2e-9. Independent root scaled residual
  <=1e-55 and its initial padded signs bracket the unique fixed point.
- eps_ret/(1+abs(K_hat)+Delta_K)<=2e-11;
  eps_forward on the same scale <=2e-9;
  eps_boundary/(1+abs(b0_MP*exp(c_ret)))<=2e-11;
  abs(delta_e)/(1+abs(z_star)+abs(g_E U_star)+abs(g_N N_star))<=2e-9.
  Each numerical discrepancy is separately bounded; a large error budget
  cannot substitute for an accurate implementation.
- Excess over each common cost bound and the true-model target bound,
  divided by 1+abs(K_star)+Delta_K, <=2e-10. Physical-boundary bound excess
  divided by 1+abs(b0_MP*exp(c_target)) <=2e-10. The purely binary design-
  to-controller logit identity (using its stored target state) has error
  <=5e-12 times 1+abs(z_design)+abs(e_design). This numerical identity is
  distinct from the separately recorded true-model delta_e.
- Observed absolute G_K <=q_safe+1e-12, in addition to the analytic compact-
  domain bound; it is not used to choose a smaller contraction factor.
- No autodiff framework is imported by the candidate/execution. Record source
  verification of no backward/gradient-optimizer call and zero backward calls
  by construction; do not misrepresent this as zero factorization or forward cost.

All original rows, candidates, failures and timings are retained create-only.
No result selects a new lambda, gain budget, interval, target or tolerance.
The result must distinguish QP optimality, actual fixed-point target error,
and task-label learning. No generalization, training-time speedup, full-physical-
parameter edit, arbitrary recurrent-network edit, or task-label training result
is claimed. Independent protocol/source review precedes the first execution.
