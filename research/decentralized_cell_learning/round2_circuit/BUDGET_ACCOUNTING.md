# Shared budget caps and the larger-budget reference

This clarification is fixed before the new test scoring. It does not change
the arms, fits, splits or development choices in `PROTOCOL.md`.

Equal budget means a shared upper bound, not inserting dummy calls into a cheap
baseline. This experiment retains direct pooled/fixed/random baselines without
such padding. The dense-mean arm is a larger-budget reference; it must not be
described as spending the same budget as lazy selection.

Each expert has 60 action rows plus two template rows in each of four blocks:
68 rows times 63 features = 4,284 scalar feature-weight products. All of these
rows are evaluated by the native head. The five-output router has seven rows
including its templates, so four native policy evaluations add 1,764 products.

| Arm | Router heads | Child heads | Feature-weight products per query |
| --- | ---: | ---: | ---: |
| pooled / fixed / random | 0 | 4 | 4,284 |
| learned_lazy | 4 | 4 | 6,048 |
| dense_mean | 0 | 20 | 21,420 |
| learned_eager | 4 | 20 | 23,184 |

The shared 6,048-product upper budget admits pooled, fixed, random and learned
lazy. All retain the full 60-output choice. Direct pooled is allowed to use
less than the budget. A full dense mean of two experts already needs 8,568
products, so the five-expert dense arm does not fit this upper bound. At a
23,184-product cap all six arms fit; using that cap does not require every arm
to exhaust it. This is exact arithmetic-shape accounting, not a hardware FLOP
measurement: the implementation uses integer arithmetic, also adds bias and
accumulates values, hashes bindings, checks rosters and serializes responses.

The actual API attempts/completions, CPU time, process wall time and bytes are
therefore retained alongside this accounting. There is no fixed wall-time
deadline controller, network budget, distributed allocation or energy meter in
the present driver. Comparisons should use the measured quality-cost frontier,
with the exact-equality eager/lazy pair answering the execution question and
the direct pooled arm answering whether that route is worth adopting.
