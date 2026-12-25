# Direct conditional learning after the assistant transfer result

This is declared after seeing the three panels in the [first study](ACTION_ZH.md).
All are development data. Keep its three task orders, grouped delay, projection,
equal task weighting and controls. Freeze this design before fitting any new
conditional counters. No archive reward, timing, text or task identifier as input.

## Hierarchy

Use a common stem storing only two nonnegative counts per visited prefix.
The eight branching keys in order are the previous visible speaker, the
first tool verb class of the last assistant action (0 for no call), whether
that call name has appeared before, length bucket of the current tool
streak, the number of visible user messages, number of assistant calls,
number of assistant messages without a call, and whether the last call
was parallel. Count buckets are the number of passed cutoffs 1,2,3,5,9.
A zero verb also covers no previous assistant. Use deterministic routing.
There is a root plus 8 levels. No order selection by realized performance.

Each node predicts its Krichevsky–Trofimov (KT) mean with prior Beta(1/2,1/2).
Compare nine single-depth predictors, a hierarchical interpolation with
parent strength 4 and the Bayesian mixture over all prunings that stops
with probability 1/2 at each internal node and must stop at depth 8.
Use past task counts only. The mixture's root evidence uses joint likelihood,
whereas Brier scoring uses the separate frozen pre-task marginals. Report
the difference between joint and separate log scores, and the coding bound
against the best pruned tree with its structural cost. Do not infer a Brier
guarantee or an iid sampling model from the coding inequality.

HIA should compute node forecasts and the two recursive combinations with
Q22 nearest rounding (half up) and reject invalid counts and probabilities.
The host manages grouping and topology and computes log evidence in float64.
Check every native result against an integer reference. Include cold replay,
a task-label intervention holding visible inputs fixed, exact small-tree
enumeration, maximum error against real-valued predictions, and state sizes.

Primary development criterion is strictly lower mean task Brier loss of the
Bayesian mixture than both role-specific ridge and pooled ridge from the
first study in every panel. Report step Brier as well. Keep the result even
if another rule does better. Secondary diagnostic on the same public
aggregate count tables: recompute predictions after reordering entire tasks
(1,024 shuffles, PCG64 seed 61224107, each panel shuffled separately from
the same array of permutations of arrival indices). Compare the mixture,
strength-4 interpolation and all fixed depths. Report ranks and paired gaps.
This excludes ridge from the reorderings and cannot support any claim about
order robustness against it. No overlap of data with independent confirmation
is implied.
