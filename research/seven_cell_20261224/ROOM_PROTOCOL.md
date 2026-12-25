# Predicting the value of a retained observation at horizon two

Freeze before acquiring the UCI Occupancy Detection (357) archive for this
study. Use the original datatraining.txt only to fit, and report datatest.txt
and datatest2.txt separately. This is a public benchmark of a single site.
The first test period can precede the training period. There is no promise of
independent buildings, deployment, causal intervention on occupants, or RSI.

## Information and budget

Keep the original time order within each file. Use disjoint pairs starting
at row 1. Require increasing timestamps and 45–75 seconds per transition,
or stop and document the exception. An odd final test row gets the same
single-step marginal as a first decision without continuation. A trailing
training singleton does not enter the pair counts. Each pair starts afresh.
At each step reveal only the cheap context: hour in [8,18) versus outside,
and CO2 bucket with cutoffs 500, 650 and 900 ppm. The only costly observation
is whether the measured light is at least 200 lux. At most one purchase
per pair. Charge 1/32 per purchase, in units of squared probability error.
Also report 1/128 and 1/8. These are experimental prices. No collection
of new images, physical sensor control, contact or downstream action.

Predict recorded occupancy at each step. If the first observation is bought,
its one-bit value is available on the second decision, but buying again is
prohibited. Neither occupancy label is available at either decision. Train
a probability table for (x0,z0,y0,x1,z1,y1) with one unit of mass added
to each of the 1,024 cells after scaling all pair counts by 256, where
x is the eight-way cheap context, z is paid light, y is occupancy.
Use only marginals that match the actual read set. Keep training fixed.

## Decision rules and evaluation

Use the two-step Bayes rule minimizing expected summed Brier losses and
paid prices. At step two compare the two conditional Bayes risks when a
purchase is still possible. At step one compare buying immediately then
retaining z0, against skipping then making the optimal second decision.
Use exact rational arithmetic to audit every model state and a bounded
integer HIA implementation for risk, probabilities and the action comparison.
Use Q22 nearest half up, break purchase ties by declining. Report all
action mismatches. The optimality claim concerns the empirical model only.

Controls use the same predictions, except for the explicit memory ablation.
Include never buy, always first, always second, myopic at each opportunity
with reuse, and the two-step rule with its first light forgotten at step
two (same actions). A singleton has no second purchase. All policies
receive the same information opportunities. Also compare the post-hoc
best constant timing separately, without using test scores for selection.

Freeze the fitted tables and the source before testing. Generate predictions,
prices, and read logs in a process without labels, check deterministic
restart at a pair boundary, then score the frozen streams in a separate
process. The public archive contains both features and outcomes. Process
separation tests a software contract, not independent custody. Audit each
access plan and run the cheap features with flipped unpurchased light bits.
The primary criterion is strictly lower mean paid Brier loss per minute
than all four ordinary strategies on both test files at 1/32. The
predeclared memory ablation is diagnostic. Report transitions, purchase
timing, accuracy, loss, read budget, and native counts. No recombination
of the two test panels or changing the price to rescue a result.
