# Can each receiver learn online when to trust nonlocal data?

Use the same outer-account public simulation and disjoint flight-number
panels as direct_cancel_graph. Within each receiver and panel, fix
one deterministic hash order over reservations using no simulator
status. Also evaluate the reversed schedule separately. These are
replays without true arrival times. Training tables are fixed. Rebuild
the final eight sender tables without pilot screening, check dense
sum parity against direct_cancel_reduce and charge a 14-transfer
reduction. Keep separate full and opposite-number streams.

Predict with a convex mixture of the local-only and dense no-query
forecasts. Use scalar ridge regularization 1 centered at local, and
a second learner centered at 1/2. The primary method retains sufficient
statistics and clips the fitted scalar only for prediction. Compare the
equivalent curvature-scaled gradient update on the unconstrained state
and a gradient update projecting the state after each step. Include
ordinary projected gradient with step 1/4 and frozen local, dense and
half-mixture controls. Use rational checks and a boundary counterexample.
Derive an exact path regret accounting identity and an upper bound
against any fixed blend in hindsight. Retain per-receiver evidence.

A naturally observed label at zero incremental price is only a
hypothetical accounting control with the same transcript as full
feedback. The simulator actually reads statuses to construct it.
No natural user feedback or refusal event is observed here.
Every online decision precedes any current status lookup. Give all
learners the same observed label, obtained by the direct_cancel_read
early-stop ordered audit, either on all requests, every fourth request
starting at the first in each receiver stream, or never. Count actual
status calls and separate them from scoring costs. Compare equal-budget
adaptation and static baselines plus the price threshold against the
zero-feedback fixed strategies. Do not adapt on labels outside the
purchased schedule. The advice target is independent of the simulated
decision. Labels from other users are not transferred. The guarantee
applies to the observed subsequence, and only to the complete stream
when all labels are observed. Derive the exact omitted term.

Lock program and complete causal decision transcript before assessment.
Report worst and average receiver effects, order sensitivity, regret,
and disclosure that this reuses a known fixed simulation. No new release,
real payments or empirical claim about foundation-model training.
