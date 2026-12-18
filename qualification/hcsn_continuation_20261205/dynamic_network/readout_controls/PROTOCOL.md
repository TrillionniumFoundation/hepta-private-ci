# Post-primary controls for hidden learning versus head fitting

Written on 2026-12-05 after some primary results were visible and before this
supplementary experiment ran. This is a predeclared follow-up to a diagnosed
comparison gap, not part of the original primary grid and not fresh blind data.
The original test populations have already been observed. Weak or negative
results are retained, with no further candidate search on these test scores.

## Question and fixed design

Use only the three original seeds 65201,65203,65209, the same saved task arrays,
the original HCSN hidden initialization and its primary validation-selected
trained hidden weights. Do not modify the model, task or primary runner.
Require all 15 primary arms to finish before this control run starts.

For each seed construct exactly three supplementary candidates:

1. **frozen_head_adam**: keep the original hidden input/bias/recurrent arrays
   fixed; initialize the affine head by the original lambda=.01 ridge solve.
   Run 80 full-batch Adam steps on half mean squared error, learning rate .02,
   beta=(.9,.999), epsilon=1e-8 and whole-head gradient norm clipping at one.
   Check validation at steps 0,10,...,80 and keep the earliest strict minimum.
   This controls for further unregularized head fitting in the primary run.
2. **frozen_ridge_selected**: retain the original hidden arrays and choose
   lambda from [0,1e-5,1e-3,.01,1] using validation only.
3. **trained_hidden_ridge_selected**: retain the primary validation-selected
   HCSN hidden arrays and fit/select exactly the same ridge grid.

All ridge objectives are sum_i(pred_i-y_i)^2 + lambda*||w||^2 with an
unpenalized intercept. Use augmented least squares for the grid (lambda zero
uses its minimum-norm numerical least-squares solution). Record numerical rank,
singular values, normal-equation residual and selected lambda. The initial
Adam head uses the primary runner's normal-equation implementation exactly.

The ridge comparison equalizes the final head family, objective grid, labels
and validation rule. The trained hidden state has already had primary
validation-based epoch selection and extra training computation; this is not
equal total selection or optimization budget. The representations themselves
remain those of the declared architecture, with no rescaling or augmentation.

## Fixed-feature execution and cost

Extract training/validation features separately for original and selected hidden
weights. These features are fixed during each new head fit. Cached affine-head
Adam is mathematically the same head update as repeatedly running the frozen
encoder; it saves repeated encoder work. Count feature extraction, head fitting,
validation arithmetic, serialization and whole fit/evaluation process scopes.
Do not silently equate cached-head arithmetic time with whole-network BPTT time.
Report equivalence to the saved primary frozen ridge head as a provenance check.

All candidates for all three seeds are serialized and hashed in a separate fit
phase before **any supplementary test inference**. The fit phase reads only
train/validation arrays from the saved data; full file digests bind the source.
It does not read or optimize against primary test scores. The source/protocol
seal includes all imported model/runner and physical-source dependencies.

A separate evaluate phase verifies source, data, fit-report and candidate hashes,
then creates an exclusive test-access marker. Run exactly one full HCSN forward
per supplementary candidate on its original test population. Save predictions,
MSE, state invariants and elapsed time. Compare to primary frozen/trained results
by reusing their saved test predictions, explicitly labelled prior cached results.
No new model inference is made for those prior comparators.

Use NumPy/SciPy float64 on the current CPU, with one BLAS/OpenMP numerical
thread supplied by the launch command. Import/startup and method development
are outside timers that start inside the program. Existing output directories
and test-access markers are not overwritten; a failed phase is retained.

## Interpretation

A better head fit can explain a primary frozen/trained difference. A lower test
error after the same ridge procedure on trained hidden features provides more
specific evidence that the selected hidden representation changed usefully for
this task. It remains a post-primary, repeatedly observed synthetic comparison,
not a new independent generalization cohort, a pure causal decomposition of
all training effects, or an advantage over fully tuned SNNs/Transformers.
