# Post-fit head replacement on the sealed PenDigits encoders

This follow-up is declared after inspecting the first experiment. Its purpose
is to distinguish poor readout fitting from an encoder that lacks predictive
features. It is not a fresh benchmark, a first-time held-out replication, a
new algebraic method, or evidence of replacing all hidden-layer BP.

Use all 15 already sealed encoders, unchanged, and the original 5999/1495/3498
fit/validation/test memberships. Replace only the affine classifier. Apply
exactly the original four ridge penalties, `1e-6, 1e-4, 1e-2, 1`, to train-only
standardized features with an unpenalized intercept. No new penalty or encoder
may be selected using the observed test results. All five architectures and
all three seeds are retained.

The solve uses augmented FP64 least squares. Absorb centering/scaling into the
raw affine head, serialize that head to FP32, and select the earliest minimum
**serialized-head validation MSE**. Keep all 60 candidate heads, their fitting
diagnostics and validation predictions. Seal all 15 selected heads before
calculating any new test score. Preserve the old head and model unchanged.

The independently implemented NumPy features have already reproduced all
15 CUDA models on the original inputs with maximum logit difference 1.08e-5
and zero changed decisions. This follow-up evaluates FP64 NumPy arithmetic
with FP32 stored coefficients; it does not claim bitwise CUDA or native Rust
execution of the edited predictor. Record the post-serialization validation
error and raw head norm, rather than assuming an FP64 solution survives its
installed representation unchanged.

Count training feature extraction, all four solves, selection, test feature
extraction, test inference, and whole-process time separately. Also report the
already incurred body-training time for each model. Readout-only CPU cost is
not a measurement of training the entire encoder without BP. A better MSE head
is not a better solution of the original cross-entropy objective.

Report test accuracy, cross-entropy, one-hot MSE, changed class decisions and
all selected penalties. Results may improve or worsen. No output is deployed,
and no old-function retention constraint is imposed. A production publication
would need a truthful edit provenance contract; the existing BP-only handoff
must not be used to mislabel this new head.
