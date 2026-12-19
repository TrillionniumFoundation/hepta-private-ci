# Explicit tiny-eta mean-surrogate budget profile

## Status and frozen inputs

This is a new, isolated budget-planning profile. It does not modify the frozen
CE, reset-law, Torch, Colab, or model-training sources. At this protocol freeze,
the planner and its gate have not executed. The initial local file-write attempt
failed when the execution environment went offline; it created no gate execution
identity. All candidate sources were preserved as Git blobs instead.

| Artifact | Frozen Git blob |
| --- | --- |
| tiny_eta_budget.py | be3b93ef238afcb1c0884ff87d176125ea1b4579 |
| fixtures.json | 6b4297e24d476b23f64409e8e7df46ea516fed95 |
| verify_tiny_eta_budget.py | 744d41df933496533d8f2e5e55e99410c746a171 |
| bounded_runner.py | 0b0db437846405b937cfd0973cfc5f964d263a7d |
| Independent mathematical note | cee3937e2404fa8cb8d7c9889fcf8c40a9be1551 |

The companion [mathematical note](NEAR_NEUTRAL_BOUNDS_ZH.md) proves the value,
gradient, and one-sided policy-regret bounds, including their scope assumptions.

## Exact target and value budget

For a declared root law with R in fixed [L,U], let W=U-L. For eta>=0,

    0 <= E R - CE_eta(R) <= b_value = eta*W^2/8.

The planner keeps eta as an exact rational number. Integers, exact decimal
strings, Fraction and finite Decimal inputs are accepted. Binary floats and
booleans are rejected, so a positive requested eta cannot silently arrive as
an already-underflowed float zero and masquerade as the exact neutral case.
Decimal strings shown in the output are display-only; all decisions use Fraction.

The proposed mean evaluation fits the declared value budget only if

    b_value + external_sampling_error + external_machine_error <= value_tolerance.

These external errors must actually bound the mean evaluation for the declared
law and scope. The planner checks budget arithmetic, not the truth of those
claims, their probability/confidence level, or the implementation's arithmetic
error. Zero entries in isolated fixtures are declarations for those analytic
examples, not a claim that arbitrary sampled F64 means have zero error.
Other model, critic, or payoff-target errors are outside this profile's CE-of-the-
declared-law contract and require their own error accounting.

The API is:

    plan_mean_surrogate(eta, bounds, value_tolerance,
                        sampling_error=..., machine_error=...,
                        gradient=None, mean_suboptimality_bound=None)

For eta=1e-200 and bounds [-1,1], b_value is exactly 5e-201. A value tolerance
of 1e-12 permits the mean approximation if the remaining errors fit; 1e-210
does not. This does not set eta to zero or claim the exact CE equals the mean.
The fair +/-1 distribution has actual bias log(cosh(eta))/eta, with the rigorous
bracket eta/2-eta^3/12 <= bias <= eta/2. Its lower bound already exceeds 1e-210.

Failure of a sufficient uniform bound does not prove every actual distribution
violates the tolerance. It means this contract does not authorize the surrogate.
A retained-risk CE calculation needs separate precision/error control; higher
precision in a mean calculation alone does not remove its mathematical risk bias.

## Separate gradient contract

A value decision does not authorize a training-gradient substitution.
The optional gradient dictionary has these fields:

- tolerance, sampling_error and machine_error for the requested Euclidean
  parameter-gradient error;
- path_l2 bounding D2 = sqrt(E ||partial_theta R||^2);
- joint_score_l2 bounding S2 = sqrt(E ||joint_score||^2);
- regularity_declared, a boolean attesting the external mathematical contract.

D2 and S2 are L2 norms, not second moments. The contract requires fixed common
coordinates, zero-mean complete joint score, valid interchange of parameter
derivative and expectation, and parameter-independent eta/bounds. Every
applicable stochastic action, gate, reset, encoder or decoder law is counted
once. Payoff transport and the full parameter Jacobian belong in D2/S2.

For t=eta*W<1, the planner uses the exact rational upper bound

    b_gradient = t*(D2+W*S2)/(2*(1-t)).

It follows from the proved bound
0.5*expm1(t)*(D2+W*S2) and expm1(t)<=t/(1-t).
No rounded exp evaluation is used for acceptance. At t>=1 this particular
envelope is unavailable, not negative or zero. Missing moments or regularity
leave the gradient uncertified while preserving the independent value decision.

Exact eta=0 has zero mathematical gradient bias without needing D2/S2.
Gradient sampling and machine bounds are still required. That identity does
not establish the existence or correctness of a caller's mean-gradient estimate.

The outputs expose value admissibility and gradient status separately.
bounds_verified_by_planner and training_or_policy_improvement_guaranteed are
always false. No whole-training or global policy guarantee is inferred.

## Policy-regret scope

If an independent argument establishes a mean suboptimality bound delta_mean
over one fixed policy class with the applicable range contract, then

    CE_opt - CE_selected <= delta_mean + b_value.

The one-sided bias appears once. The planner does not turn pointwise sample
errors into a uniform policy-selection guarantee. A separate uniform mean
estimation error e and solver gap epsilon can establish delta_mean<=2e+epsilon;
the caller must supply that argument and any additional policy-class gap.

The fixed two-policy analytic example compares fair +/-1 with constant -0.1 at
eta=0.5. The mean optimizer is fair +/-1, whereas the CE optimizer is the
constant. The CE regret is between 0.14 and 0.15 and is bounded by 1/4, with
zero mean suboptimality. This is an arithmetic example, not a trained policy.

## Forty predeclared case groups

The gate contains 20 valid budget contracts, 16 invalid-input contracts, and
four analytic groups. All inputs and expected decisions are retained.

Coverage includes eta=1e-200 with both requested tolerances; nonzero 1e-400;
exact zero with missing moment bounds; exact-zero gradient machine-budget
absence; fixed sampling/machine budgets that consume the entire tolerance
before a positive risk bias is added; gradient moment and regularity absence;
the t=1 boundary and an exact rational t just below one; an exact 5/8 gradient
envelope; large derivative moments despite tiny value bias; zero-width value
bounds without relabeling eta; and Decimal/Fraction typed inputs.

Invalid cases cover negative values, binary floats, NaN/infinity, reversed
bounds, malformed gradient contracts and booleans.

The four analytic groups are the exact tiny Rademacher bracket; finite
eta=0.5 Rademacher evaluation at Decimal precisions 80 and 120; the one-sided
two-policy regret; and the fixed-law high-frequency payoff example

    R_theta = +/- (1+sin(K theta))/2,
    CE'(0) = -(K/2)*tanh(eta/2).

With eta=1e-200 and K=1e200, exact tanh inequalities put the gradient magnitude
between 0.24 and 0.25 while the value bias is bounded by 5e-201. This illustrates
why the separate moment contract matters. No random gradient is measured.

Before any gate execution, review corrected the binary-float-underflow fixture.
Its original JSON encoded integer zero and would have been a valid exact eta.
The final explicit marker {"$float":"1e-400"} is decoded to a float; the verifier
checks that its type is float and its value is zero before requiring rejection.
The 20+16+4 case count is unchanged. The planner's failure guidance was also
clarified to preserve the declared exact eta, including the exact-zero case;
the budget decision formulas were unchanged.

## One bounded engineering execution, after review

The planned supervisor pins all three input blobs, preserves any existing
result, and records source identities before and after execution. It uses one
CPU, nice +10, a 256 MiB address-space limit, CPU limits of 8/9 seconds and a
20-second wall limit. The gate uses only the Python standard library, contains
no RNG/model/Torch execution, and retains complete numeric results or failures.
The source bytes parsed and executed are the same bytes whose identities were
checked. Progress is written by suite and on errors, with a final pass requiring
all 40 groups and unchanged source identities.

The restored primary Python 3.12.16 environment is the intended execution site.
The actual repository just fmt gate is separate and root-owned; this supervisor
does not claim to have run it. No redundant GHA oracle or remote scientific run
is needed. Runtime outcomes and the format receipt will be appended separately,
preserving this predeclared protocol.
