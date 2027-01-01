# Pooled NDU with explicit task floors

The scope is a finite, fully enumerated development DAG, separately under each
declared transition law. The reference controller observes the original state
and cumulative exact fees. Its policy space is larger than the shared 147-weight
neural head. No result here establishes neural realizability or held-out gain.

For complete trajectory return R (including original accumulated fees), decision
count C (including the terminal decision), submission indicator D, tail mass
beta, nonnegative risk coefficient kappa and call price c, define

J = E[R] - c E[C] - kappa CVaR_beta(-R).

Use the same pooled world mixture for all expectations and CVaR. The constraints
are g=(E[R],E[D],-E[C]) >= b, where b is the original E6 parent's exact pooled
vector. This ensures the parent is feasible and excludes replacing a submitting
parent with immediate STOP. It does not impose a separate parent-tail-risk cap.

## Finite threshold reduction

For fixed policy pi, let
f_eta(pi)=E[R]-c E[C]-kappa eta-(kappa/beta)E[(-R-eta)_+].
The Rockafellar--Uryasev representation gives J(pi)=max_eta f_eta(pi). All legal
terminal losses belong to the finite union K of the augmented DAG's loss atoms.
A minimizer of the CVaR representation can always be chosen in K. Therefore

max_{pi:g(pi)>=b} J(pi) = max_{eta in K} max_{pi:g(pi)>=b} f_eta(pi).

Equivalently, the feasible occupancy polytope does not depend on eta, and the
fixed-policy objective is affine between neighboring atoms. Taking its supremum
over that polytope is convex on each interval and admits an endpoint maximizer.
When kappa=0, one threshold suffices. The fee coordinate is necessary: a common
base state reached with distinct cumulative fees can require distinct actions.

## Exact pricing upper bound

For any exact lambda=(lambda_m,lambda_d,lambda_n)>=0, maximize
f_eta(pi)+lambda dot (g(pi)-b) over all legal policies. Finite-horizon backward
induction assigns terminal reward

(1+lambda_m)r + lambda_d 1_submit - (kappa/beta)(-r-eta)_+,

charges c+lambda_n per decision, and subtracts lambda dot b+kappa eta once at the
root. Each world uses this same eta and multiplier; root values use the declared
world weights. Every feasible policy is bounded above by this value. The full
pricing policy's complete PMF is independently evaluated and must satisfy the
same objective identity exactly. Floating multipliers may be converted to any
nonnegative rational numbers: the bound remains valid after this conversion.

## Exact feasible lower bound

The finite occupancy polytope is the convex hull of deterministic policies on the
augmented DAG. A restricted master uses joint policy columns across the pooled
worlds. A basic optimum with three pooled expectation inequalities plus mixture
normalization needs at most four positive columns. This four-column statement
does not apply to six simultaneous two-law or per-world inequalities.

SciPy proposes a small support and multipliers only. Exact rational Gaussian
elimination enumerates feasible bases on that support, includes the parent,
checks every nonnegative mixture weight and all three inequalities, and forms
the complete mixture return distribution before computing its CVaR. Averaging
the component CVaRs would be incorrect. The actual feasible J is a lower bound
on the global optimum even when the current eta is not its loss quantile.

For every eta retain the smallest exact upper bound encountered; the overall
upper bound is the maximum of those values. The best feasible actual J is the
lower bound. Only their exact difference, compared with the declared tolerance,
determines closure. Duplicate pricing, LP errors and iteration limits retain an
open gap rather than establish infeasibility or optimality.

## Qualification and experiment separation

The qualification exhausts deterministic policies of three small two-world
fixtures. An independent path traversal constructs distributions; Cramer's rule
enumerates every feasible basic mixture; an independent loss-threshold formula
evaluates risk. All 36 coefficient/tail/cost cases and 432 pricing comparisons
are checked. Its inputs are unrelated to the 1,024-world confirmation cohort.
The formal experiment reuses only development_000 and development_001 from the
previously frozen exact-oracle study and never accesses confirmation results.

Background: Rockafellar and Uryasev (2000), Optimization of Conditional
Value-at-Risk, Journal of Risk, DOI 10.21314/JOR.2000.038; Altman (1999),
Constrained Markov Decision Processes, occupancy and Lagrangian formulations.
The finite fee-augmented application, implementation and experimental bounds
here are project-specific, not a claim to invent these general methods.
