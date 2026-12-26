# Route teacher corrections with feedback only after each task

This follow-up is motivated by the public, already scored
[matched trial](../teacher_transfer/PLAN.md). Keep its six task-key
splits, pinned simulation files, all eligible trial decisions, three
separate frozen SGD/Q8 feature maps and task-level normalization.
No secret evaluation set. No further teacher calls, execution or
link to a reward. Freeze this plan and program before fitting. Freeze
all newly fitted heads before measuring the online replays.

## Label and feature budget

Per panel train on exactly the existing primary pair's m decisions.
Within each task split them by the original event parity, so the first
expert sees m/2 from the first donor and the second sees m/2 from
the other donor. Both use the same penalty 4 and 241 features as
the existing pooled expert. The third expert is the pooled correction
over *those same* rows. Verify its coefficients against the locked
model. Route only these three forecasts. The two previously reported
single-donor arms use different m labels each. Compare them separately
as equal-cost-in-labels external controls, outside the expert set
and its guarantee. Never select between recorded panels using outcomes.
Do not use target feedback to fit the three experts.

Project the m rows once, charge the corrected pooled fit, time the
extra two fits and account for parameter size and internal Q8 traffic.
For evaluation, compute the same feature matrix once per target and
seed, four trials per task. Report expert-evaluation and routing costs,
feedback bits and probability volume before framing. The local simulation
does not move task data over the network. Control-only reads and repeated
order simulations are research costs.

## Aggregation

For each seed and panel start from uniform weights over K=3 experts.
Hold weights fixed for the entire target task, including all trials.
Each prediction uses only its recorded prefix and the pre-task weights.
Earlier observed assistant actions are still part of later prefixes.
Reveal a complete vector of evaluation labels to the weight update only
after computing all forecasts for that task. Use the mean of the single
binary loss $(p-y)^2$ over all eligible decisions from all its trials.
No factor of two. Update weights by $\exp(-\eta L_{t,k})$ using each
expert's task loss $L_{t,k}$. Replay in task digest order and exact
reverse order. Reset states between seeds, panels, orders and controls.

The primary forecast uses $\eta=2$ and a substitution function, with
$g_b=-\log(\sum_k w_k\exp(-2(p_k-b)^2))/2$ for $b=0,1$ and prediction
$(1+g_0-g_1)/2$. Include a derivation of scalar dominance, task averaging
using Hölder and the cumulative regret bound against each fixed expert.
Also verify arithmetic averaging at $\eta=1/2$ using exp-concavity.
Give a counterexample to treating an arithmetic forecast at $\eta=2$
as satisfying the same one-step mix-loss inequality. Test opposite
labels, endpoints, identical experts, unequal task lengths, future
feedback mutation and no partial-task learning.

## Report

Give task-weighted Brier, strict >.5 hits, weights and regret to each
of the three experts for both orders. Average metrics across seeds.
Compare the primary route with the pooled correction, both half-size
experts, static uniform average, static uniform substitution and
arithmetic exponential weighting at rate 1/2. As diagnostics only,
report the best expert per task with hindsight and the two full-size
individual donors. Include true first and second half scores by number
of tasks. For each route record the largest one-step, task and prefix
inequality violation over seeds, and check the final
$\log(K)/(\eta T)$ bound with tolerance $10^{-10}$. Test whether
the primary method improves over pooled, every expert and both external
individual donors in every panel in each order. Report failures.
Do not interpret simulated order variations as independent task draws.
