# V11 original pair-budget extension

Separate, exploratory comparison in the original V10 two-request state space.
Written before inspecting V11 media outcomes. The fixed-inventory quartet
protocol remains unchanged. There are only 167 feasible ordered complete
routes, 39 reachable exact spend levels and 116 (spend, first choice) menus
under 160000 linear MAC. Every such menu has at most two completions.
Only 16 spend levels combine multiple first choices with at least one genuine
late alternative. Measure exposure to this structural bottleneck.

Keep the same ten V10 generators, CREMA-D split, actor-balanced target,
V10 exponential loss with price and eta 1.5, paired actor resampling and seeds
as DESIGN.md, now using V10's three within-actor pair permutations. Preserve
the V10 Bellman MAC schedule exactly. Replace its 2848-MAC middle mapping by
a 178 × 16 regression of path savings over stop, and the 280-MAC late mapping
by a 56 × 5 regression, executed only for each selected first action. Use
visible event and prefix statistics. Choose shrinkage only on development.
Count nonlinear statistics and table lookups separately from linear MAC.
Each arm computes the same score tables and first and late recommendations.

A selects the highest predicted joint savings over all 167 routes at the
middle clock. Its total spend is locked for all arms of that pair. It commits
both actions. B keeps A's first choice and maximizes late predicted savings
over the same-price completions. C chooses the first action at this same
price by adding a calibrated future correction to each menu's maximum middle
score, then applies exactly B's late rule. When only one completion exists,
the correction is zero. Otherwise, estimate the mean **realized** payoff
change from following the late rule instead of the committed winner, by menu
and absolute middle margin. Use actor-held-out controller predictions on
training actors and a fixed number of empirical margin bins, testing one
global multiplier over {0, .25, .5, .75, 1} on development actors. Never
force this correction positive. Realized change can be harmful even when
the value of perfect information is nonnegative.

Report CE(C) − CE(B) for first-decision value, CE(C) − CE(A) for total
feedback, CE(B) − CE(A) for the isolated late effect and clairvoyant gaps at
the same spend. Log actual active counts, exact linear MAC, first changes,
frequency with room to reallocate, and paired actor intervals. C's multiplier
may be zero. Report this explicitly along with an unshrunk sensitivity.
The V10 samples have been reused. This is not an independent replication.
