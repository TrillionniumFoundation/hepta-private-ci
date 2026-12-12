# Extend the existing witness to every admitted native continuation-head word

This is a post-result mathematical extension of the already computed TRAIN64 witness. There is no new fit, target selection or model evaluation. The first arithmetic inspection found that all 50 nonzero multipliers belong to action rows and none to the budget/epigraph rows. Its action-row stationarity residual has L1 norm approximately 4.8273684513e-15. The earlier bounded-domain result remains unchanged.

## Native parameter domain

The actual pinned Rust `matrix_ok` checks each network matrix element in [-1e6,1e6], and the bias admission uses the same interval. The source uses separate binary64 products and explicit left-to-right summation for the 48-term dot, followed by bias addition. With all other parameters frozen, the previously emitted hidden vector at every complete state remains unchanged. Each of its 48 finite tanh coordinates lies in [-1,1].

Let theta contain the 147 absolute Q-head coefficients, theta0 the original values, and z=theta-theta0. For the existing exact target rows Az<=b_delta and the fixed nonnegative action multipliers y, let s=A^T y. A necessary condition for any real-affine realization in the native absolute parameter box |theta_j|<=M, M=1,000,000, is

    K_abs = -b_delta^T y - s^T theta0 - M ||s||_1 <= 0.

This is the exact minimum of s^T(theta-theta0)-b_delta^T y over that box. Unlike the original certificate, it imposes no L1 edit budget and no radius16 displacement restriction. It still concerns the original frozen encoder and Belief, not arbitrary modifications to the whole network.

## Explicit binary64 error allowance

Use the conservative one-operation relative error constant u=2^-52 and absolute exceptional-small-number allowance eta=(M+1)2^-1022. This also dominates gradual-underflow errors; the M factor covers a flushed subnormal hidden operand multiplied by a coefficient of magnitude at most M. All exact and rounded intermediate values here are far below overflow.

For the explicit 48 products and left-to-right sums, initialize S=E=0. At each product, its error is at most e_p=uM+eta. Before the next addition, the magnitude of its unrounded operands' sum is at most S+M+E+e_p. Update

    E <- E + e_p + u(S+M+E+e_p) + eta,
    S <- S+M.

After 48 iterations, add the bias with

    E <- E + u(S+M+E) + eta.

This exact rational recurrence bounds the difference between each native Q score and its exact affine evaluation on the same native hidden words. Verify E<=2^-18; use the larger simple bound E_Q=2^-18. The source has 48 products, 48 running-sum additions and one bias addition. Neither the native terminal score nor the hidden encoder is being approximated by a second implementation: those words remain fixed inputs to this certificate.

If a native candidate selects the desired action, each corresponding exact affine inequality can be relaxed by at most delta plus E_Q for a continuation-versus-fixed-terminal comparison, or delta plus 2E_Q for two continuation scores. This is only a necessary condition and thus covers native ties conservatively. Therefore

    K_abs > sum_i y_i (delta + n_Q(i) E_Q)

proves that no admitted native Q-head coefficients can realize all of these fixed target decisions, even without a required positive native action margin. Exact residuals and the arithmetic allowance are both charged for.

## What this does and does not establish

The primary claim is impossibility of this selected fixed-B decision map with any Q-only edit admitted by the current profile. It is not a statement that no Q edit can improve mean return, that all 4,324 network parameters are insufficient, or that no root-optimal policy exists. Statewise optimality and root performance are different requirements.

For each supported state, separately inspect whether the restricted Bellman interval proves a unique maximizing action. If all supported decisions are uniquely optimal, the same certificate rules out a globally state-optimal Q-only policy on this training cohort. Otherwise report the weaker selected-map claim. A predeclared second, purely algebraic witness sets multipliers for ambiguous supported states to zero; report its exact result even if the residual correction makes it inconclusive. No new optimizer is allowed in this extension.

The labels and unique-action classifications are bound to the complete native graphs and the prior interval-DP archive. The separate independent review must validate those interval calculations. None of these facts authenticates a real trading environment or makes the test schedules available for fitting.
