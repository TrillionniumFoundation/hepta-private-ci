# Scalar calibration diagnostic

This is an adaptive follow-up on the already examined official PenDigits test,
not an untouched confirmation study. The fixed protocol gives each of the 15
original BP heads and 15 preselected analytic MSE heads the same positive scalar
calibration using **validation labels only**. The convex objective is solved by
bracketed derivative bisection over the predeclared inverse-temperature interval
`[1e-6,100]`. All 30 scales and validation logits were sealed before this
follow-up's test scores were computed. No head/ridge/checkpoint was reselected.

## Results

Three-seed means on the same 3,498 official test examples:

| Body | BP raw CE | BP calibrated CE | MSE raw CE | MSE calibrated CE | BP / MSE accuracy, unchanged by calibration |
|---|---:|---:|---:|---:|---:|
| phase | 1.20893 | 1.14184 | 1.84339 | 0.64841 | 67.381% / 80.513% |
| leaky | 1.17630 | 1.11729 | 1.84318 | 0.59018 | 68.620% / 82.009% |
| surrogate_lif | 1.05004 | 1.03194 | 1.96719 | 0.95395 | 66.619% / 70.202% |
| transformer | 0.24537 | 0.27467 | 1.78433 | 0.39323 | 93.539% / 87.240% |
| mlp | 0.22735 | 0.26842 | 1.70748 | 0.25592 | 95.254% / 93.148% |

Positive scaling leaves every class decision unchanged. The MSE heads'
small logits explain much of their uncalibrated cross-entropy penalty: fitted
inverse temperatures are about 9.3–12.1. Calibrated phase and leaky MSE heads
have lower test CE than their corresponding calibrated BP heads. Their
accuracies still remain below the small MLP/Transformer in this budget.

Validation-optimal calibration does not guarantee test improvement. Both
Transformer and MLP BP heads have worse test CE after calibration; these
failures are retained, with no test-based decision about whether to calibrate.
This is particularly relevant because train/validation examples come from the
original training writers, whereas the official test uses other writers.
The experiment does not identify that shift as the unique cause of the change.

## Costs and scope

The full new CPU diagnostic, including source hashing, independent feature
forwards, 30 scalar fits, all validation/test scores, and compressed artifacts,
took **2.518442702 seconds** on this host. Mean scalar-fit costs are about
0.033–0.047 seconds per model/family. The original 15 GPU fits still cost
**66.596 seconds** in total. MSE heads also retain the prior post-fit procedure's
**2.636-second** complete CPU wall time; those costs are not removed by a fast
scalar calculation. GPU and CPU costs are separate measured resources, not a
claimed universal hardware-independent training ratio.

The two families share each body feature computation in this diagnostic.
`shared_validation_feature_seconds`, `shared_test_feature_seconds`, and
`original_fit_selection_seconds` appear in both family rows for attribution;
count them only once per body/seed when totaling the combined experiment.
`prior_mse_edit_seconds` applies only to the MSE family and reports its earlier
feature extraction plus four solves/selection, not that procedure's full I/O.

This removes a calibration confound from the earlier comparison. It neither
turns MSE regression into the exact multiclass CE optimum nor eliminates
hidden-network BP. Source/protocol seals, all validation logits, scales,
certificates, and resulting predictions are retained in `calibration_results/`.
