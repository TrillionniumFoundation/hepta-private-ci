# Tighten the uniform one-read guarantee using observed cancellations

Continue the direct_cancel_coin public task, prior tables and prices.
For each request consider either skipping and retaining the prior or
committing to exactly one observation. Evaluate expected Brier gain
over an independent uniform leg conditional on an arbitrary fixed
assignment. No dependence of the assignment on the random index.
No real payments, policy changes or writes. Keep the illustrative
seed, pure opposite flight-number training and full holdout.

Resolve D exactly. Optimize forecasts after N and C jointly, using
the distinct feasible sets at those observations. Prove sufficiency of
the five worlds all N, one C and otherwise N, all C, one D and
otherwise N, and one D and otherwise C. Use a probability mixture
of uniform permutations of those worlds and a Bayes forecast for
each resulting signal to upper-bound any committed one-read policy.
Handle pure two-label cases, single legs, missing signals and zero
masses. State the scope of any minimax argument and why deterministic
visible selection or a response chosen after the index differs.

Obtain numerical proposals via SLSQP and convert primal forecasts and
nonnegative normalized world weights to exact rational probability
vectors. Compare with the earlier shift-plus-projection feasible policy.
Use exact lower and upper checks for every case, independently recompute
the primal lower by enumerating all status counts and verify the dual
via the corresponding conditional class distributions. Target width
10^-7 unhalved Brier units, report all failures and remaining widths,
distinguish solver status from verified bounds. Disclose the number
of values that cannot order a purchase at any registered price.
Buy only when the exact feasible lower bound strictly exceeds price.
Report gross guarantee, conditional expected realized improvement,
one fixed-seed realization, pathwise exceptions, actual charges and
account-level gains. Compare with the deterministic guard, the prior
uniform shift, and the previous expected-value single-query forecast.
Do not use post-audit outcomes to choose forecasts. Include solver
cost and compact aggregate checks, without publishing records.
