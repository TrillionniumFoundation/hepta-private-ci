# Pooled NDU with task floors and an explicit tail-risk ceiling

The fourth constraint is CVaR_beta(-R) <= r0, the original parent's pooled
tail loss. The existing three are mean return >= m0, submission probability
>= q0, and mean inclusive decision count <= n0. Worlds are mixed before CVaR.

## Exact finite union

For a threshold eta, let H_eta = E[(-R-eta)_+]/beta,
g_eta = (E[R], Pr(submit), -E[C], -H_eta), and
b_eta = (m0, q0, -n0, eta-r0). Fixed-eta feasibility is g_eta >= b_eta;
the fixed-eta objective is f_eta = E[R]-c E[C]-kappa(eta+H_eta).

Let K contain every terminal loss in the complete fee-augmented graphs.
Every policy has a CVaR-minimizing threshold in K. Hence the maximum actual
NDU over policies satisfying all four constraints equals
max_{eta in K} max_{pi: g_eta(pi)>=b_eta} f_eta(pi).

Proof: each actually feasible policy can choose its minimizing loss atom,
giving identical objective in the fixed-eta problem. Conversely fixed-eta
feasibility implies actual CVaR <= eta+H_eta <= r0, and its actual NDU is
at least f_eta. These two inequalities give equality of the optima.
All loss knots remain necessary when kappa=0 because the risk constraint
still depends on eta. The parent need not be feasible at every threshold.

## Exact objective upper bound

For rational lambda>=0, max_pi[f_eta(pi)+lambda dot(g_eta(pi)-b_eta)]
is a valid upper bound. Full-DAG pricing uses terminal value
(1+lambda_1)R + lambda_2 1_submit
 -(kappa+lambda_4)(-R-eta)_+/beta,
per-decision cost c+lambda_3, and subtracts
lambda dot b_eta + kappa eta from the pooled DP value.
The complete returned PMF independently checks this DP identity.

## Phase I for thresholds that may be infeasible

Maximize -t subject to p>=0, t>=0, sum p=1, and Gp+t*1>=b_eta.
This is always feasible: choose any policy and its largest nonnegative
constraint deficit as t. For any exact lambda>=0 with sum lambda<=1,
D_eta(lambda)=max_pi lambda dot g_eta(pi)-lambda dot b_eta
is an upper bound on the phase-I optimum. The Lagrangian coefficient of t
is sum lambda-1<=0. A strict exact D_eta<0 excludes feasibility at this eta;
an exactly recovered t=0 mixture establishes feasibility. Numerical solver
failure or exhausted iterations establishes neither result.

Floating LP multipliers only propose a rational lambda. Clip to nonnegative
values and, for phase I, divide by max(1,sum lambda). Full-DAG pricing uses
reward lambda_1, submission lambda_2, decision cost lambda_3, and hinge
lambda_4. Every resulting bound remains valid without optimal multipliers.

## Sparse mixtures and open gaps

Four constraints plus normalization give a fixed-eta basic optimum with at
most five deterministic policies. A phase-I basic point with t>0 uses at
most four policy columns; one with t=0 may use five. Recover rational bases,
then verify all probabilities and constraints exactly. Compute actual CVaR
and actual NDU from the complete mixture PMF for the global feasible lower
bound. Take the largest objective upper bound over all non-excluded eta.
An open phase-I case retains its upper bound and is never silently dropped.

The domain is the finite augmented graph, separately for each transition
law. It does not establish shared neural-weight realizability, weight-radius
feasibility, population generalization, or production adoption.

Background: Rockafellar and Uryasev (2000), Optimization of Conditional
Value-at-Risk, https://sites.math.washington.edu/~rtr/papers/rtr179-CVaR1.pdf;
Altman (1999), Constrained Markov Decision Processes,
https://www-sop.inria.fr/members/Eitan.Altman/PAPERS/h.pdf.
