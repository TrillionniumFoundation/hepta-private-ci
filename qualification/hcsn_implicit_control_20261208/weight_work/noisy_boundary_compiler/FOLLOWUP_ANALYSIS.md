# Fixed-results follow-up: prediction transfer bounds

Declared after the initial 160-fit experiment was complete. The first
experiment found that global feature-norm times parameter-error bounds are
valid but too loose to certify useful precision. This follow-up changes
no fit, teacher, target, hyperparameter, holdout, threshold, or acceptance.

Only recompute the deterministic design matrices of the saved contexts and
derive prediction perturbation bounds using `d_hold N A_plus`. For ridge,
include both the explicit shrinkage bias and the regularized transfer
matrix; for constrained LS use its numerical convex objective-gap bound,
or report the posterior residual-based bound. The teacher is feasible for
the declared row trust ball. Holdout teacher features appear only in this
post-fit verification, never in fitting.

Record these as conditional finite-context certificates, not uniform OOD
guarantees. Keep the much looser original whole-context-domain bounds in
RESULTS.json. Include numerical root/solve residuals. Verify that both the
noise-based and posterior bounds contain the already recorded autonomous
boundary error to floating comparison tolerance 5e-11. Seal the original
RESULTS.json hash before and after this analysis.
