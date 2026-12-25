# Follow-up fixed before its execution

This follow-up is performed after the official test scores of the original plan
are known. It will not evaluate a new candidate on the official test set or use
those labels for candidate selection.

1. Certify exact rank of the first 49 augmented original-training feature rows
   using rational F32-to-prime-field conversion at prime 2,147,483,647. A nonzero
   determinant establishes full column rank over the rationals (denominators
   are powers of two and invertible modulo this prime). This is an exact witness,
   not a floating singular-value threshold claim.
2. Compare the serialized representative ridge and MSE-gradient heads to the
   exact minimizer of the identical standardized-feature ridge objective.
   Calculate the nonnegative quadratic objective gap directly from the difference
   vector, plus objective-gradient infinity norm. Do not call a capped optimizer
   fully converged.
3. On the original training set only, make one new stratified 80/20 split using
   seed 20261204. Protect the original affine head scores on the first K fit rows
   for K in [0,10,20,40,49]. Compute an SVD nullspace in standardized augmented
   feature coordinates and fit a ridge-regularized delta inside it, alpha=1e-6.
   Record fit and internal-validation behavior, original-correct retention,
   protected real-arithmetic score drift, and protected complete-F32-forward
   drift after checkpoint serialization. These are exploratory training-split
   measurements; they do not constitute new independent-test wins.
4. Full rank implies that exact preservation of all original affine outputs on
   all training rows leaves only zero head delta. It does not imply that
   preserving class decisions is impossible, that a finite F32 arithmetic map
   is globally linear, or that additional features cannot help.
5. Replay only the already-fixed original experiment unchanged for complete
   wall-clock timing and confirm identical candidate SHA256 values. This is a
   timing/identity check, not a new model-selection round. Include sourcing and
   physical-feature costs separately; record both kernel and full experiment
   costs and note shared-host contention.
