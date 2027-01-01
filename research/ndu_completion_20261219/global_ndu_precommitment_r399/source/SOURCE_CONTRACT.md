# Global terminal NDU exact embedding kernel — source contract

Status: SOURCE_ONLY; no import, AST pass, candidate call or native qualification has occurred.

## Objective and scope

For a terminal net payoff Y and fixed beta >= 0, delta > 0, the kernel represents
J(Y) = E[Y] - beta*delta*(sqrt(1 + Var(Y)/delta) - 1).
For eta and lambda >= 1 it computes the rational quantity
G = E[Y - beta*(Y-eta)^2/(2*lambda)] + beta*delta - beta*delta*(lambda + 1/lambda)/2.
The exact identity J-G = beta*(delta*(lambda-lambda_star)^2 + (eta-E[Y])^2)/(2*lambda),
lambda_star = sqrt(1+Var(Y)/delta), proves G <= J. It is not a numerical square-root approximation.

The finite API accepts exact Fraction beta in [0,4], delta in (0,4], and a declared
payoff interval [L,U] within [-4,4]. The source bounds are a declared subset, not a
claim that every full-matrix payoff or physical generation law fits this interface.
The physical terminal law, transition law, cost ledger, encoder, model, policy,
inner optimizer and statistical event remain external inputs.

## embedding_value

Input evaluation must have exact Evaluation type, exact Fraction mean/second/variance,
variance = second - mean^2, L <= mean <= U and 0 <= variance <= (mean-L)*(U-mean).
These checks establish internally consistent bounded scalar moments. They do not
establish that the actual model or observed generator produced that terminal law.
eta lies in [L,U]; lambda lies in [1,64]. The result contains the two expectation
terms and their sum. For an admitted complete call there are exactly 19 checked
Fraction arithmetic operations, independent of numeric values.

A lambda ceiling of 64 does not by itself cover the analytic optimizer for every
admissible delta. embedding_value makes only a pointwise surrogate-value claim.

## outer_grid_bound

eta_grid and scale_grid are exact tuples with 1..17 exact Fraction entries, strictly
increasing, with eta endpoints L,U and scale first endpoint 1. A degenerate interval
uses a single entry. Every scale entry lies in [1,64]. The final scale must satisfy
lambda_max^2 >= 1+(U-L)^2/(4*delta); otherwise the call refuses.
This square comparison includes every lambda_star allowed by the declared support.

Let h_eta and h_lambda be the largest adjacent gaps, zero for a singleton.
The returned outer discretization error is
beta*(h_eta^2 + delta*h_lambda^2)/8.
At most 289 parameter pairs and exactly len(eta_grid)+len(scale_grid)+10 checked
arithmetic operations are used by an admitted call (maximum 44).
This is only an outer approximation bound. Total policy suboptimality additionally
requires a genuine inner error epsilon_inner for the original policy class and a
simultaneous evaluation error E_eval, giving the separate bound
outer_error + epsilon_inner + 2*E_eval.

## Inherited arithmetic and journal contract

joint_moment_state.py is fixed to SHA256
1287a5be501790bb2409adc2c90a96637917ff242bdcc7b8eb0910a7c60141db.
A fresh exact dict is required. Every numeric input and each completed rational
arithmetic result must fit 256 numerator/denominator bits. Work permits at most
8192 checked arithmetic operations. Arithmetic overflow is a refusal even if a
later cancellation would have fit. First error and completed prefix are retained.
No clamp, implicit float conversion, model call, provider call, H call, budget
mutation or policy activation is introduced. SOURCE_ONLY does not imply that
these refusal paths have been observed in an execution.

The two parameters remain fixed across an episode for the original global
precommitment objective. Optimizing them afresh in each conditional state changes
the criterion. An unrestricted Bellman solver is valid for a policy class closed
under admissible history pasting with a sufficient state; it can only give a
relaxation upper bound for a restricted shared-parameter neural class.
