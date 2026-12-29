# Offline minimax direction with fixed score controls

This standalone numerical module uses NumPy. It has no embedded samples, runtime integration, publishing, policy decisions or training-data loader. Synthetic tests run with `python3 -BO -m unittest test_strong_readout`. Package imports are also supported.

## Contract

Instantiate `LinearTrial(features, scores, labels, groups, count, controls)` once on a frozen row order. A row has one real-valued feature vector, one fixed parent logit vector and an integer target class. Use integer group IDs from zero through count minus one, with every group present. Supply control logit matrices in the same class order and on the same rows. Bind feature extraction, source, group coverage and parent identity outside this module.

`propose()` returns one binary64 increment (last row is the intercept), the last smooth-maximum weights and a numerical diagnostic. No native model is produced. The caller must independently enforce the native codec, actual score semantics, rounding bounds, group checks and evaluation rules. Refuse to replace the parent on any missing prerequisite, numerical failure, failed check or indeterminate sign.

## Objective

For augmented features X, parent scores Z, residual R equal to the original softmax minus target indicators and increment D, the nominal displacement is XD. The group loss bound is the residual inner product with that displacement plus one quarter its squared norm. This follows from bounding the score-direction variance by half the squared norm and integrating the second derivative along the segment. Add a global bound with half the squared parameter norm. Normalize each by its respective original residual energy.

Also include the exact grouped cross-entropy difference from the smallest group total among the parent and fixed controls, with the same energy normalization. For each previously correct row include the alternate-class score minus the target score for every alternate class. These are sufficient conservative constraints to protect previously correct rows when strictly negative. Requiring preservation of every previous success is stronger than retaining the count.

The maximum of these convex terms is smoothed with seven fixed log-sum-exp temperatures. The Hessian is the weighted Hessian sum plus the gradient covariance divided by the temperature, with a small quadratic term for conditioning. Each temperature uses at most 15 Newton steps and each step at most 24 line-search probes. Only the last iterate is returned. The continuous optimizer's diagnostic is neither a proof of infeasibility nor a license to use the update. External, independently checked bounds are necessary for any such mathematical claim.
