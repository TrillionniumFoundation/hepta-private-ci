# Frozen-feature readout comparison, 2026-12-04, preregistration v1

## Question and scope

On every already-frozen representation in the latest complete MHEALTH comparison,
does a directly compiled ridge or shrinkage-LDA affine readout match or improve a
bounded cross-entropy gradient fit with the same fit and validation information?
This is exploratory follow-up on a historically exposed task and test set. It is
not a fresh blind evaluation, a new encoder training result, or evidence about
private trading utility. No pocket4 input or checkpoint is used or transmitted.

The fixed panel contains seeds 65003, 65017, 65029; eight Hepta encoders (price or
phase, fixed or adaptive, resting or legacy), GRU, Transformer, and CfC at t=0.1
and t=1. All encoders are the already-frozen step-zero sources. Native dimensions
are 108, 42, 32, and 48, respectively. Both native and original fixed projected32
features are included: 72 logical representations, 69 distinct because each
Transformer projected32 representation aliases its native representation. No arm
or seed is removed because its earlier validation or test score is unfavorable.
Every fit uses the same 1845 labels, validation uses the same 275 labels, and the
single selected-head test stage uses the same 550 labels. All 12 classes are used
in macro-F1, with zero-denominator class F1 defined as zero.

## Frozen candidate menus

There are exactly three candidates per method and representation, ordered as
listed. This equal menu cardinality is not a claim of equal optimal HPO or equal
compute. Data, sample IDs, labels, frozen representations, and selection rules
are matched; objectives and compute requirements are explicitly different.

1. **Ridge/SVD:** lambda = (0.001 * d / 108) times [0.1, 1, 10]. With one-hot Y,
   minimize ||XW+b-Y||_F^2/(2*n) + lambda*||W||_F^2/2. Bias is unpenalized.
   Center X and Y using fit rows only, take one independently recomputed thin SVD
   per representation, and compile the three closed-form solutions. The middle
   candidate matches the original comparison's objective and lambda exactly.
2. **Pooled-covariance shrinkage LDA:** alpha = [0.01, 0.1, 1]. Compute empirical
   class means and positive class priors on fit rows. The within-class covariance
   is sum_i (x_i-mu_yi)(x_i-mu_yi)^T / n, with the maximum-likelihood denominator n.
   Set Sigma_alpha = (1-alpha)*Sigma + alpha*trace(Sigma)/d*I. Compile
   W_k=Sigma_alpha^{-1}*mu_k and
   b_k=log(pi_k)-mu_k^T*Sigma_alpha^{-1}*mu_k/2. Alpha is dimensionless;
   trace(Sigma)/d has squared feature units. This is a generative discriminant,
   not the same MSE or CE objective. Nonpositive total variance invalidates the
   candidate; there is no adaptive jitter menu or extra candidate.
3. **Cross-entropy gradient:** lambda = (0.001*d/108) times [0.1, 1, 10]. Minimize
   mean_i[-log softmax(XW+b)_yi] + lambda*||W||_F^2/2, with unpenalized bias.
   The numerical lambda menu matches ridge but the loss units and geometry do
   not. Each candidate starts independently at W=0, centered log class priors.
   Full-batch analytic gradients of the affine readout are passed to SciPy
   L-BFGS-B, maxiter=200, maxfun=500, maxls=20, gtol=1e-6, ftol=1e-12, maxcor=10.
   There are no warm starts, restart attempts, minibatch choices, encoder
   derivatives, temperature fitting, or outcome-dependent candidate additions.
   A finite iterate at a documented iteration/evaluation limit remains an
   eligible budget-limited candidate; numerical/line-search failures do not.

For CE only, use fit-only, regularization-aware RMS coordinates
s_j=sqrt(mean_i[(X_ij-mean(X)_j)^2]+lambda), Z=(X-mean(X))/s, W=V/s,
b=c-mean(X)@W. The actual regularizer is lambda*||V/s||^2/2. Thus the change of
coordinates preserves the specified raw-feature objective. Every candidate must
pass direct raw versus transformed objective/logit/gradient equivalence checks
at its initial and terminal iterate, normalized tolerance 1e-8. Gradient
checks compare dF/dV=(dF/dW-mean(X)^T*dF/db)/s and dF/dc=dF/db. A separate fixed
synthetic central-difference check runs before reading research feature arrays.

## Selection, serialization, and test separation

For each representation and method, select by validation correct count, then
larger macro-F1, then smaller raw W Frobenius norm, then earlier menu index. Only
finite, qualified candidates are eligible. If any representation/method has no
eligible candidate, publish incomplete/failure evidence and do not open test in
this experiment. A nonconverged but finite CE limit result is explicitly tagged.

All candidate W/b, validation metrics and diagnostics are saved. Every selected
ID and its array-file SHA is frozen in a single immutable selection seal covering
all 69 distinct representations and 207 selected heads (216 logical heads after
aliases). A separate evaluate process verifies the seal, plan, source and array
hashes before reading any test feature or label array. It evaluates only these
selected heads, once. A later read-only verifier may recompute metrics and affine
scores from saved arrays to audit arithmetic; it cannot change selections.

Fit uses only the fit/validation descriptors in its prepared manifest. Test
descriptors are held in a separate manifest. Original result JSONs contain
historical metrics and have already been reviewed; this design prevents new
test-guided selection but cannot make the historically exposed task blind.

Primary metrics are accuracy and 12-class macro-F1. Fixed-temperature (T=1)
softmax NLL and multiclass Brier are diagnostic only; ridge scores are not fitted
probabilities and LDA can be overconfident. Record train/validation quality for
all candidates and test quality for all selected heads, all arm/seed/mode rows,
descriptive three-seed means and sample standard deviations. Do not claim that
three seeds or the fixed subject split establish a population superiority.

## Numerical qualification and objective evidence

All source JSONs and arrays are verified against pre-existing SHA-256 pins,
shapes, dtype/endian and payload hashes. No encoder is imported or invoked.
Original lambda ridge parameters and validation scores are independently
reconstructed and compared with existing artifacts. Ridge normal-equation and
bias residuals must be <=1e-10 when normalized as in the source contract.
Positive regularization makes the centered MSE coefficient problem strongly
convex; report the computed residual-based optimum-gap diagnostic
||g_W||_F^2/(2*lambda)+||g_c||^2/2, where these are gradients in centered
coordinates (W,c=b+mean(X)@W), and quadratic objective differences against
other fitted readouts at the middle ridge lambda. These are floating numerical
diagnostics, not outward-rounded formal proofs. LDA reports covariance spectrum,
shrinkage condition and linear-system residual. CE reports objective, train
metrics, iteration/evaluation counts, raw/transformed gradient norms and exact
solver termination message. No method is described as globally optimal beyond
its justified fixed objective and numerical qualification.

## Resources and stop rules

Use the existing ROG cached public features on one CPU thread, nice=19,
CPUQuota=100%, MemoryMax=2 GiB. A pure synthetic, no-research-data timing run on
Python 3.14.4, NumPy 2.3.5 and SciPy 1.16.3 required 0.00898 s for an 1845x108 SVD,
0.00278 s for three LDA fits, and 0.04553 s for three CE fits (27-29 iterations).
Even the 200-iteration allowance is small compared with copying all cached
features and provisioning a GPU. CPU is therefore cheaper for this isolated
readout task. No Colab/Kaggle allocation is made for it.

The fit process has a fixed 600 s internal deadline and 660 s supervisor limit;
the evaluation process has 120/150 s limits. Stop rather than enlarge the grid,
omit a slow arm, change a numerical gate, or restart a censored candidate. Save
failure/partial evidence and preserve the no-test-on-incomplete rule. Count all
independent SVD/eigendecompositions, candidate fits, optimizer iterations and
function/gradient evaluations, all fit/validation/test affine applications,
file verification, selection and serialization. Report per-method fit time and
the complete process wall/CPU time separately. Shared feature I/O is charged
once and disclosed rather than hidden or multiplied by aliases. Preparation and
the earlier independent artifact audit are separate measured costs.

## Input and source provenance

The adjacent machine-readable PLAN.json pins all three original fit results and
metadata, the latest primary heldout result, source contracts, the original and
final source manifests, and the complete-results collection. The independent
144-endpoint audit verified 1108 physical NPY files, zero reported-metric error,
maximum primary/cold score difference 1.975197783110616e-12 and zero class
mismatches. Its result SHA is
5f66e39e8aa7f3faf6e38b3dbce193f7eeeee49e04e35f1b5a5a2d21da070eef;
its executed source SHA is
c8a943427341af2459f9970472268587ebda1af00ac5b1c09ee894346d30531c.
This verifies saved numerical artifacts, not fresh encoder replay or production
admission. All new outputs use a separate experiment identity and directory.
