# Locked pooled-covariance LDA readout follow-up — 2026-12-04

This plan is fixed before fitting or evaluating any LDA candidate in this round.
The original official test set has already been used in the checkpoint's history
and in the completed ridge/CE experiment. Its baseline and prior candidate scores
are known. This is a new, explicitly exploratory hypothesis evaluated once under
a locked protocol, not a new blind cohort or independent confirmation.

## Pinned inputs and scope

- Source revision: 494689d10dde0883f9140b9ed6c42f1c97833fac.
- Source model SHA256: 2efca33c1270f0f38ca8489db93dbc4ca3326111a48700a3014efe792dcc4f74.
- UCI archive SHA256: 1e02bea023613c2b11c9492f6f34caf975420455934f3527d270cee9a1f03b64.
- Frozen CE comparator SHA256: 62da56b145c3502626cee28bf259aec90a75945262bf28f33143c71c2ce48335.
- Frozen ridge comparator SHA256: 3ed3db2c13fecc2cb29584bbbdde982abca75457593eb5942a1b09c920953411.
- Use the 48 F32 features of the original 24-cell physical model. Recompute all
  7,494 training features with the already verified complete scalar forward and
  require byte equality with the existing feature cache before fitting.
- Edit only words [2174,2664): 480 readout weights and 10 intercepts. Preserve
  the first 8,704 model-container bytes exactly. No encoder, table, gain, reset,
  feature definition, sample population or original locked plan is modified.
- No gradients are used for LDA. Computing statistics and fitting this classifier
  is supervised statistical learning and must not be described as no training.

## Mathematical construction

For each fitting population, compute global feature mean c and population
standard deviation s in F64. Require every s to be positive and finite; use
z=(x-c)/s. For class k, compute its mean mu_k and empirical prior pi_k=n_k/N.
Every one of the 10 classes must be represented in the fitting population.

Compute the maximum-likelihood pooled within-class covariance
S = sum_i (z_i-mu_yi)(z_i-mu_yi)^T / N, using denominator N, not N-10.
Set tau=trace(S)/48 and S_alpha=(1-alpha)S+alpha*tau*I.
For alpha>0 and tau>0 this is positive definite, with
lambda_min(S_alpha)>=alpha*tau. Symmetrize the computed covariance before the
solve to remove floating-point asymmetry. Do not form an explicit inverse.

Solve S_alpha V = [mu_0,...,mu_9] by F64 Cholesky and triangular solves.
Set beta_k=log(pi_k)-0.5*mu_k^T V_k. Standardized logits are z^T V_k+beta_k.
The raw-feature checkpoint parameters are W_k=V_k/s and
b_k=beta_k-c^T W_k. The class-common Gaussian quadratic term is omitted because
it cancels in both argmax and softmax. This posterior interpretation depends on
the shared-covariance Gaussian assumption; calibration is an empirical question.

A Cholesky failure, nonfinite result, or normalized infinity-norm backward
residual exceeding 1e-10 makes that alpha invalid. The residual denominator is
max(tiny, ||S_alpha||inf*||V||inf+||mu^T||inf). There is no pseudoinverse, added
eigenvalue floor, covariance-denominator change or solver substitution after
seeing results. If a split has no valid candidates, report failure and do not
evaluate the official test set.

## Fixed internal selection

1. Use three stratified 80/20 splits within the original training set, with seeds
   17, 29 and 43 and the same train_test_split convention as the earlier study.
   Each split fits c, s, mu, S, tau and pi using only that split's fitting rows.
   The original frozen encoder had already seen the full original training set;
   internal validation is held out only from this new LDA fitting.
2. The exact shrinkage grid is:
   0, 1e-10, 1e-9, 1e-8, 1e-7, 1e-6, 1e-5, 1e-4, 1e-3, 1e-2,
   0.1, 0.25, 0.5, 0.75, 1.0.
3. Serialize every eligible grid head to F32 and run the complete scalar model
   on that split's validation rows. Select highest correct count, then lowest
   mean multiclass NLL, then lowest mean multiclass Brier, then larger alpha.
   Brier is sum_k(p_k-onehot_k)^2, averaged over rows. Softmax/logsumexp metrics
   are calculated in F64 from the actual F32 scalar logits.
4. Refit each selected alpha on all original training rows, recomputing every
   statistic. Produce three candidates. Seed 17 is the sole primary candidate;
   seeds 29 and 43 are selection sensitivity checks, never an opportunity to
   choose a better test result. Duplicate final heads are reported as duplicates.
5. No temperature fitting, class-specific covariance, probability calibration,
   gradient warm start or additional hyperparameter search is allowed.

## Seal and single formal test evaluation

Before opening official test labels in this round, persist the plan SHA256,
source-code and library identities, training split identities, all 45 validation
records, selected hyperparameters, fitted F64 geometry, candidate binary hashes
and exact edit domains. The fit process reads only the archive's training member
and the training entries of the feature cache. Hashing the complete pinned ZIP
for identity does not inspect its test labels.

The evaluation command creates an exclusive test-access marker before reading
test rows. It refuses a second invocation in this result directory. One fixed
evaluation covers the original checkpoint, the already fixed CE and ridge
comparators, and all three sealed LDA candidates. No selection or refitting
occurs after test access. Reproduce the baseline full-output reference SHA256
cd6ae86eb645f766f369b1eb0ea675a6e3c1f9cf17de91e94b55662ff7096abb.
Require identical encoder features for every candidate and comparator.

For each LDA candidate, record four arithmetic views of the same fitted head:
standardized F64, equivalent raw-feature F64, serialized F32 parameters with F64
accumulation, and actual complete F32 scalar execution. Report accuracy, NLL,
Brier, argmax disagreements and logit drift to separate parameter quantization
from accumulation. These are diagnostics of fixed candidates, not extra choices.

Report original/CE/ridge and LDA accuracy, per-class accuracy, NLL, Brier,
corrections and regressions against both original and fixed CE, head/delta norms,
parameter extrema, changed words and prefix/inverse-patch preservation. Report
2,000 paired-bootstrap accuracy-difference intervals using seed 721 and exact
McNemar two-sided p values. These descriptive example-level intervals do not
account for writer clustering, historical test exposure or hypothesis selection.

## Cost and structural evidence

Measure complete fit and evaluation wall times, with distinct source-validation,
training-feature replay, per-split covariance/solve/validation, final-refit,
serialization/sealing, full-test-forward and metric/statistics scopes. Include
all 45 grid evaluations. Do not compare a kernel-only time with the previous
CE lifecycle cost. Existing CE hyperparameter/refit timing is reused as historical
evidence, not rerun or claimed to share identical host conditions.

Record covariance spectra, condition numbers and solve residuals. On training
features only, count bit-identical representation groups with conflicting labels
and the resulting deterministic-classifier upper bound. A positive collision
certificate limits every readout on those examples; absence of a collision does
not prove linear separability. Retain the prior exact augmented-feature rank-49
certificate: preserving every old real-affine output still permits only zero
head delta. No outcome of this experiment establishes all-task preservation,
fresh-cohort improvement, trading profit or a global NDU optimum.
