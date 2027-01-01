# Preserving the parent decision in two calibrated Pen readouts

Experimental CPU postprocessing of a pair of ten-score arrays. Supply already verified and authorized parent and candidate models with identical features, class order, row order and calibration. The scores in the reported development check use the existing HTC1 transformation. A caller needs both model results for the same observation. There is no training, storage, registry update, approval or dispatch in this module.

## Two rules

The reference index p is the first maximum of the parent. Agreement uses the complete candidate scores when the first maxima agree and returns the complete parent otherwise. This preserves the parent's class including the tie rule.

Projection minimizes the sum of squared changes to the candidate subject to the score at p being at least 1/4096 above every competitor. To derive the real minimizer, subtract the margin from the candidate at p. Call this shifted vector v. For a fixed winning height h, minimize each other term by replacing v[j] with min(v[j], h). The remaining objective is

    (h - v[p])^2 + sum(max(0, v[j] - h)^2 for j != p).

Its derivative is strictly increasing and continuous. Its zero is the mean of v[p] and all competitors above the solution. Visit the competitors in descending order. Append a value only when it is larger than the current mean. The updated mean lies between the old mean and the appended value, so every included value is at least the new mean. Once the next value is no larger than the mean all remaining values are inactive. The resulting mean solves the derivative equation. Restore the margin at p. This proves the unique real minimizer. The proof concerns distance to candidate scores and does not imply an improvement in accuracy or log loss.

## Numerical contract

Scores are finite binary64 values within the finite binary32 range. The implementation uses binary64 arithmetic. The exact-real projection and its rounded representation can differ. A successful projection checks that p remains the unique maximum. If rounding collapses that order, the result is a Resolution error. No general lower bound on the rounded gap is promised. Agreement only requires preservation of the first maximum.

For fixed scores the output label is the parent label for both rules. Therefore the numbers correct are identical in every subset when labels and the tie rule are fixed. It also means a correct change of class by the candidate is lost whenever the parent was wrong. The rules affect the remaining scores and may change log loss in either direction. The method requires computing both readouts and retains the deployment obligations for two artifacts.

## Local checks

From this directory, use a disposable output directory.

```sh
set -eu
scratch=$(mktemp -d)
for opt in 0 3
do
    rustc +1.96.0 --edition 2024 --test -D warnings -C "opt-level=$opt" decision.rs -o "$scratch/test-$opt"
    "$scratch/test-$opt"
done
```

The independent real-input experiment used historical development data. It provides no prospective or independent user evidence. An application must still establish current model authorization, compatible generations and whether any additional scoring cost is justified.
