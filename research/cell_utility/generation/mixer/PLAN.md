# Learn to mix two exact suffix models

[Fixed order](../COLLISIONS.md) tests disagree about whether three and
four byte histories help. Use the same exposed development and test panels.
Compare the simplest exact skip model B (orders 1,2,5) with the consecutive
model A (1 to 5). Both include order 0. Form B + u(context) × (A−B)
with a scalar u in [0,1]. This is a real generative distribution. The
weight may depend on the prefix and the fitted histories but never on the
upcoming symbol. All inputs remain public simulation data. No individual
predictions, per-user reports, word strings, weights or suffix counts
will be released.

For each of eight owners fit base counts on the other seven. Use the
excluded owner's transitions to learn the mixture. Build features from
context-only statistics of the available suffixes (support, distinct count,
dominant share, repeat or whitespace, disagreement norms and concentration).
Lock the feature and derivative implementation before evaluation. All
targets in these held-out transitions contribute their exact multiplicity.
Refit both experts on eight owners for assessment. Check that deleting
an owner affects the features for remaining participants, and scope any
sufficient-statistics claims to a fixed expert bank.

The primary is a closed form linear readout fitted to squared error of the
entire 257-symbol vector with ridge 1 including bias. Clip u at inference
time. Compare with a fitted constant (zero ridge), fixed 0, .5 and 1,
a matching linear gradient method on the identical loss, and a small
hidden model trained by backpropagation on actual log loss. Use the
unclipped training optimum for the linear proof. Verify the derivative
and the normal equation, and compare clipped and unclipped empirical
squared loss. Also report the exact best fixed mixture under log loss
on training data, found by scalar bisection. State when an endpoint
is optimal. Keep timings for shared data, statistics, solves, gradient
updates and evaluation separate. Charge each method the shared cost
that it actually requires. Show how much of a purported editing
advantage persists after these costs.

Require simultaneous positive mean per-dialogue reduction in bits per
symbol for the primary versus both endpoints and the fitted scalar log
mixture on both panels, Bonferroni paired dialogue bootstrap (10,000
draws, seeds 24122696/7). For comparison against the hidden model,
predefine tolerance .01 bits/symbol for both upper adjusted bounds,
eight comparisons in the family total. Also require lower loss than both
endpoints on replies absent from training. The timing criterion is a
smaller median end-to-end fit CPU over three complete single-thread runs
than the hidden model, charging shared preparation once to each and
including any method-specific preprocessing. Do not infer general deep
model speed or task success. No tuning after results.
