# Removing incumbent-weight bias in sparse circuit selection

This exploratory follow-up uses only the 127 training and 34 test SGD
files of [relay](../PLAN.md). No dev. Earlier graph search accepted 3 of
420 cycle changes and trailed a fixed numeric ring. Previously exposed
test labels have influenced the question. They may not select a topology
or change any training rule during this study. No independent user claims.

## Frozen comparison

Retain all previous parsing, virtual endpoints, split A and B, two steps,
tied updates, Adam, batch 512, ten epochs, 1,634 scalar slots and binary
classification objective. Draw eight distinct cycles. First use the
numeric cycle and its reversal, followed by six distinct nonnumeric
uniform permutations with seed 2412820. Reuse all eight in two layouts.
The original stride layout is primary. As a control, separately permute
the 64 structure columns and 256 lexical columns with one stream seeded
2412821, then take the same strides. Each endpoint keeps 8+32 inputs.

Independently shuffle A dialog indices with seed 2412822. Hold its first
quarter aside for selection by mean per-dialog Brier, train on the
remainder. For each layout and each of three paired seeds 2412823, 2412824,
2412825 fit every candidate from the same initialization and batch order
for that seed. Pick the lowest mean holdout Brier after averaging the
three seed losses, ties by candidate index. No weights are reused between
candidates. No gradients through the holdout. Charge all candidate fits
and selection passes, separately from the cost of deploying one winner.

Next refit each cycle on all B dialogs with fresh initial values and the
same paired order across candidates, using seed plus 100. Fit the selected
cycle also in a single parallel communication round with the exact same
input reach and message budget. Fit a single dense MLP at the same
parameter count and order. Feed the MLP the original features for both
layouts since a column permutation is absorbable into its first layer.
Freeze model digests, selection scores and decisions before test. Report
seed spread, step-balanced accuracy, dialog-weighted hit and Brier,
and 4,000 paired dialog bootstrap intervals (seed 2412826) after averaging
losses, with communication bytes and elapsed time. No parameter averaging.

## Falsification

Require the primary winner to improve Brier by at least .001 relative
to each of the numeric cycle, the uniform mean risk across all eight
cycles, its parallel variant and the MLP. Also require positive Spearman
rank agreement of the eight selection scores with test scores, and at
least .001 gain over mean risk in the permuted layout when selected in
that layout. A numeric winner cannot clear all four comparisons by
construction. Report if any candidate could satisfy the numeric and MLP
criteria even under hindsight. Include rank of each selected order,
all candidate risks, same-layout rank agreement across seeds, ranks
when each selected topology is used under the other layout, and the
fixed numeric gap against mean risk in each layout. Use all test labels
only for the final audit. Feature regrouping can change task difficulty,
so its effect cannot be attributed entirely to learned organization.
