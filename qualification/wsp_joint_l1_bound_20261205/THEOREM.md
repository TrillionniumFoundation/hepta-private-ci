# A residual-corrected exact lower bound for the selected joint Q edit

This proof concerns only the selected target index 1 in the frozen TRAIN64 joint safety system. It bounds the minimum L1 increment within that sufficient affine-action polytope. It does not optimize model value, neural architecture, L0 sparsity, other targets, new schedules, or arbitrary real cost contexts.

Let `d ∈ R^147` be the Q-parameter increment and `t ∈ R^147` its absolute-value auxiliaries. Let `x=(d,t)` and `c=(0,1)`. The original sufficient action comparisons, with **final** margin `δ=2^-20` and the fixed per-Q rounding allowance `ε=2^-35`, give `A x ≤ bδ`. Include the 294 rows `d_j-t_j ≤ 0`, `-d_j-t_j ≤ 0`, and the budget row `sum(t) ≤ 128`. The original bounds are `-16 ≤ d ≤ 16` and `0 ≤ t ≤ 16`.

The exact real optimization problem is

`v* = inf cᵀx subject to A x ≤ bδ, d∈[-16,16]^147, t∈[0,16]^147`.

The auxiliary rows make its objective equivalent to minimizing `||d||1` subject to the action constraints and the two stated budgets. The terminal/STOP-only comparisons have no editable coefficients; they are separately checked against the actual fixed score words and exact index-based tie order.

For **any** exact vector `y ≤ 0`, every feasible point satisfies

`cᵀx = yᵀA x + (c-Aᵀy)ᵀx ≥ yᵀbδ + (c-Aᵀy)ᵀx`.

Put `r=c-Aᵀy` and separate its two 147-coordinate blocks. Relax the auxiliary domain to `t≥0, sum(t)≤128` while retaining the exact increment box. Its support-function minimum is explicit:

`min r_dᵀd = -16 sum_j |r_d,j|`,

`min r_tᵀt = 128 min(0, min_j r_t,j)`.

Therefore

`L(y) = yᵀbδ - 16 ||c_d-A_dᵀy||1 + 128 min(0, min_j(c_t-A_tᵀy)_j) ≤ v*`.

The budget row may also remain inside `A`; this only yields another valid inequality and does not invalidate the domain relaxation. Ignoring the upper bounds on `t` makes the lower bound potentially weaker, never unsound. No exact dual stationarity, complementarity, or sum-normalization assumption is needed. Residuals are explicitly charged over the bounded domain.

The selected stored HiGHS solve used a conservative F64 RHS for internal `2δ`, not the final original contract. Its retained `ineqlin.marginals` are used only to supply a numerical dual proposal. Decode each recorded marginal as its exact F64 rational and set `y_i=min(marginal_i,0)`. Rebuild **all** original `bδ` entries from the fixed native hidden words, actual trained Q parameters, fixed terminal score words, original margin, and original roundoff allowances. Using the internal RHS in the lower bound would prove a different problem and is forbidden.

The lower bound is computed entirely in integer/Fraction arithmetic. The accepted candidate's 91 changed words give a feasible point with `t_j=|d_j|`; independently recheck every final action comparison, constant comparison, protected word and budget after reloading the exact candidate JSON. Its exact upper bound is

`U = 110101985492055091871 / 9223372036854775808`.

Since the objective is nonnegative, the certified bracket is `[max(0,L(y)), U]`. If the lower endpoint exceeds `U`, refuse the certificate as inconsistent; never clip it down to the candidate. Report the raw lower bound, the nonnegative lower bound, absolute gap `U-max(0,L(y))`, and relative gap divided by `U`. A wide or negative raw lower bound is a valid retained outcome.

A portable support certificate will retain the complete marginal-word identity and all nonzero proposed dual rows with their actual F64 state contexts. An independent verifier can reconstruct those coefficients, original-margin RHS values and residual corrections without running the optimizer or the model. The separate full producer audit also checks all zero-weight rows, matrix ordering, auxiliary rows and candidate feasibility. Neither stage redoes the mathematical qualification of the reference environment; that remains the pinned prior input contract.
