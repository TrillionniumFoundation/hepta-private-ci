# One safe-union Q147 proposal: necessary affine rows and actual acceptance

This source is prepared before optimization. Only a separately recorded parent approval after source freeze may start it. The previous structural result permits continuing: both exact local and conditional grouped raw mean upper bounds are 0.09266384012780687, exceeding 2^-20. This does not prove an attainable Q147.

## Family

All 59,256 states from the same disclosed 128 worlds are retained. Let V0 be the archived exact KEEP value. The exact nonnegative one-step-advantage mask is already authenticated by the zero-solver structural study. Any policy selecting from that mask everywhere has nonnegative full value delta by reverse induction with nonnegative branch weights. Exact row normalization is unnecessary for this raw-law statement. This is a sufficient family, not the entire noninferior-policy family.

The body, physical model, and one serialized B49 remain fixed. Of the three fixed scores STOP/terminal4/terminal5, only their actual first-index maximum can win. Every legal Q action is retained. Removing the other fixed scores is justified for this decoder and does not force an action from the old desired policy.

Every state is assembled separately. No group intersection, identical-H decoder theorem, or old-score-equality extrapolation is used to delete a state or action.

## Outer constraints

For each state with an unsafe effective action, choose one safe witness i. If multiple witnesses exist, let z_i be binary and sum z_i=1. If one exists, its rows are unconditional. If all effective actions are safe, no constraint is needed.

The exact affine score t_a is the dyadic dot product for a Q head and the captured actual F64 word for a fixed head. A true selected safe i obeys
t_j-t_i <= epsilon_i+epsilon_j
for each unsafe j, provided each actual Q forward differs from its exact affine expression by at most epsilon=2^-30.

The source checks gamma100 against the entire outward coordinate box and includes underflow error. The old Q capture itself has that bound. Consequently
L_a = old_score_a-epsilon-Rcap*sum|H|,
U_a = old_score_a+epsilon+Rcap*sum|H|
are valid exact rational bounds for any Q word in the box. Fixed-score bounds are singletons.

Choose M as an upward-rounded F64 number at least max(0,U_j-L_i-epsilon_i-epsilon_j). Then
t_j-t_i + M*z_i <= epsilon_i+epsilon_j+M
does not constrain a deactivated witness and is a necessary active ranking inequality. The implementation moves fixed score constants into the RHS using exact Fraction arithmetic, then rounds that RHS upward. The same rounded M word is used on both sides; rounding M in only one place would be unsound.

The outer rows admit unsafe first-index ties. They therefore cannot certify a policy. Numerical feasibility tolerances, numeric optimality, and numerical infeasibility also cannot certify actual acceptance or global exclusion. The stored serializable endpoint gets the complete actual F64 argmax test.

## Norm and objective

The total allowed squared displacement is sum(Q0_j^2)/4. Subtract the exact frozen B displacement to obtain the available Q radius. Outward coordinate bounds contain the ball but are not the ball. Minimum L1 displacement only proposes one point. It does not minimize L2, optimize NDU, or exclude an in-ball point when that one endpoint lies outside the ball.

The whole serialized four-head checkpoint is reloaded. Exact Fraction squares of all 196 old/new head words decide the joint norm before replay. No margin or secondary endpoint is chosen after the outcome.

## Memory and execution accounting

The first pass counts every required row and every possible stored coefficient. Maximums are 400,000 rows, 20,000,000 stored coefficients and 240,000 selector binaries. Data are preallocated float64 and indices/indptr int32. The CSR plus CSC conversion uses at most approximately 480 MB of coefficient/index arrays at the cap, plus row/column pointers, small vectors, inputs and solver-owned storage. The whole job and children have a 2 GiB hard memory boundary; the solver's allocations are not claimed to fit by this estimate alone.

Exactly one SciPy milp call uses time_limit=120 seconds, node_limit=10,000, mip_rel_gap=0, presolve, one HiGHS thread, parallel off and seed0. The installed wrapper's verbatim unknown-option forwarding is source-pinned. No trial solve is used to test the settings. A numerical infeasible result remains unproved.

The solver call count, construction, solve, replay, native-child CPU and wall costs are preserved. Any failure leaves its prefix. A failed process is not rerun under the same scientific contract.

## Actual complete gates

A finite in-ball endpoint receives original-source input reconstruction, one shared immutable body evaluation and both full four-head readouts at every old state. Original hidden/score and fixed-B score word parity, actual first-index safety, and all non-Q parameter words are checked independently.

Both old and new actual policies receive separate reverse and recursive exact raw-value calculations. The normalized-law kernel is separately source/binary pinned; it receives actual current score vectors and must return the same chosen actions. Every normalized delta must have nonnegative lower bound. Pooled raw mean and normalized lower mean must both exceed 2^-20 for qualification. Zero or unresolved intervals do not become positive claims.

The normalized kernel in this study is a research score-input verifier, not the runtime checkpoint-admission tool. The native 4373-word gauge qualification is a different experiment. No new world, holdout access, gradient update, production deployment, or cost-adjusted value claim is made here.
