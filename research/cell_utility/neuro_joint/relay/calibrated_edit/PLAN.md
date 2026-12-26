# Move the second moment to a separate calibration split

This is a new surrogate objective. Preserve the [native 241-coordinate
feature path](../native_edit/PLAN.md), Q8 code, three seeds, eight
source grouping, penalty four, 512-row feedback chunks, Adam controls
and source 3 deletion. Freeze source and partition rule before fitting,
then fitted state hashes before testing. No tuning, feature selection,
spectrum cutoff search or held-out fitting.

## Isolation

The previous models used all B histories, so retrain fresh models for
this experiment. Require unique dialogue histories and partition the
7,938 B dialogues by NumPy default_rng(2412895) permutation of their
original ascending dialogue indices. The first 3,969 train the base
and determine fixed Q8 limits, the remaining 3,969 provide unlabeled
input for the second moment only. Neither the input to the solver nor
the schedule uses calibration outcomes. A feedback remains the original
eight groups of 83,762 rows. Recheck disjoint dialogue sets, the
training snapshot and test-history exclusion. The same public histories
have been used in earlier work. This repartition is not a new corpus.

## Proposed editor

Let C be the calibration empirical *uncentered* second moment of the
241 fixed columns, including intercept. Compute it once in float64
from the native float32 feature matrix, and diagonalize it once.
Retain the eigenvectors and eigenvalues with only tiny negative
roundoff projected to zero. Track each feedback source's row count
and right side b = F' (y - p) using the same float32 chunk products
and double accumulation as the native mixed ridge. After every source,
directly set the correction to

    v = (4 I + n C)^(-1) b

where n and b are cumulative. Withdraw a source by subtracting only
its count and right side and solving again. Prove optimality for the
surrogate, not the original empirical risk. Give a perturbation bound
on the change from the true feedback solution, using a normalized
second moment discrepancy. Audit discrepancy and the bound at half,
complete and after deletion, including the case where it is vacuous.
Report a stress case duplicating only the first source for all feedback
blocks without rebuilding C or changing the precommitted editor.

## Cost and scoring

Use the new base for all methods including the [native controls](../native_edit/PLAN.md).
Run calibrated, native mixed ridge using A statistics, same-feature Adam,
native full BP and original full BP with independent training passes and
separate clean seven-source rebuilds. Require original surviving inputs
to be recomputed in each clean replay. A calibrated rebuild may reuse
the independent B spectrum. Report its acquisition, memory and traffic
explicitly, including a separately recomputed cold spectrum check.
No A-derived features or partial results cross methods, repetitions
or clean rebuilds. Record precomputation and online costs independently
per seed and repeat in random order (default_rng(2412896), three repeats
per seed, BLAS single thread). Charge the full spectrum preparation to
cold calibrated learning. Report conditional amortization across
independent reuses of the same immutable feature map and calibration
distribution. Compare CPU and wall times including initial setup, new
feedback, source withdrawal and clean rebuild. Use the same median and
at-least-seven-of-nine paired speed criterion on each cost convention.

Report test Brier and dialogue-weighted hit at half, full and removed,
4,000 paired bootstrap draws, preconditioner storage, labels and rows
used per phase. For the complete version require improved point Brier
over the new Q8 baseline by at least .001, no more than .0005 worse
than native mixed ridge, and under 1e-7 maximum probability difference
between subtraction and clean survivor rebuild on every seed. Preserve
negative results and separate any warm-cache speed result from a cold
start. A B-derived basis cannot be recomputed from A alone. No claim
that the original BP-trained representation or its costs disappear.
