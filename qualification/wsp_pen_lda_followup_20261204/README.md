# Pooled-covariance LDA as a frozen PenDigits readout edit

## Result

The preregistered LDA construction improves the original checkpoint's accuracy
from 82.3328% to 86.1063%, but fails to approach the already fixed CE head's
92.8245%. Its NLL is worse than the original checkpoint's, despite a modest
Brier improvement. It is a useful negative result for the proposed replacement
of discriminative head fitting with this particular closed statistical program.

All comparisons below use the same physical encoder and original 3,498-row
official test split. The primary candidate was fixed to seed 17 before fitting.
Seeds 29 and 43 are two additional stratified holdout selection checks, not
three-fold cross-validation or three independent encoder-training replications.
[Recorded evaluation](run/evaluation.json)

| Head | Correct / 3498 | Accuracy | Mean NLL | Mean multiclass Brier |
|---|---:|---:|---:|---:|
| Original | 2880 | 82.3328% | 0.593747 | 0.273701 |
| Earlier fixed ridge | 2985 | 85.3345% | 1.768146 | 0.759990 |
| Earlier fixed CE L-BFGS | 3247 | 92.8245% | 0.238633 | 0.107490 |
| LDA seed 17, primary, alpha=1e-8 | 3012 | 86.1063% | 1.041881 | 0.246966 |
| LDA seed 29, alpha=1e-8 | 3012 | 86.1063% | 1.041881 | 0.246966 |
| LDA seed 43, alpha=1e-9 | 3009 | 86.0206% | 1.042476 | 0.246992 |

Brier here is the mean of the sum of squared probability errors across all ten
classes. It is not raw-logit one-hot MSE. NLL and Brier are computed stably in F64
from the full F32 scalar model's logits.

The primary LDA head is 0.7719 percentage points ahead of the fixed ridge head,
but 6.7181 points behind the fixed CE head. This protocol supports neither CE
replacement nor adoption of the LDA head. It does not establish that every LDA
variant fails, because only the prespecified training-selected candidates were
evaluated on the official test split.

## What was fitted

Let x be the original model's 48 frozen F32 features. On each fitting population,
compute F64 population mean c and standard deviation s, then z=(x-c)/s. For each
class k, estimate its empirical prior pi_k and mean mu_k. The pooled within-class
covariance uses the maximum-likelihood denominator N:

\[
S=\frac1N\sum_i(z_i-\mu_{y_i})(z_i-\mu_{y_i})^\top,\qquad
\tau=\frac{\operatorname{tr}S}{48},\qquad
S_\alpha=(1-\alpha)S+\alpha\tau I.
\]

For a common Gaussian covariance, the class-common quadratic term cancels from
the posterior discriminant. Solve S_alpha V_k=mu_k and set

\[
\beta_k=\log\pi_k-\frac12\mu_k^\top V_k,\qquad
\ell_k(z)=z^\top V_k+\beta_k.
\]

The existing raw-feature head can represent this exactly in real arithmetic:

\[
W_k=V_k/s,\qquad b_k=\beta_k-c^\top W_k.
\]

This uses class statistics and a Cholesky solve, with no parameter gradients.
It remains supervised statistical learning. It is classical discriminant
analysis adapted to the checkpoint's exact parameter geometry; it is not an
experiment demonstrating semantic understanding of arbitrary weights by GPT.

Ridge uses total-feature covariance and a one-hot squared-error objective.
LDA uses within-class covariance, Mahalanobis class offsets and priors.
Neither objective is the actual conditional cross-entropy optimized by the
fixed CE comparator. Under a misspecified class-distribution model, solving
the statistical construction accurately does not optimize the desired
classification or probability-quality objective.

## Locked procedure and source identity

[PLAN.md](PLAN.md) and [plan_lock.json](plan_lock.json) were written before any
LDA fitting. The plan's SHA256 is:

    b7e84f7222590f42b409a425142cab5fd61bb8b0f57b22db3ef3ff4b2fd0a44a

The lock records 2026-12-04 06:21:45.696095 UTC. No prior locked plan or first-round
candidate seal was changed. The implementation's SHA256, sealed before official
test access, is:

    1f64b1379d0217e9699d631f6ba7cf2b3b410ca7477789fbd0f6dd0d44e7c84a

The training process read the archive's training member and training cache
entries only. It recomputed all 7,494 training feature vectors through the
complete scalar model and required their F32 bits to match the existing cache.
All normalization, means, covariances, trace shrinkage and priors were computed
from each fitting subset separately.

The three stratified 80/20 holdouts used seeds 17, 29 and 43. The 15-point
shrinkage grid was 0, 1e-10 through 1e-1, 0.25, 0.5, 0.75 and 1.0. Selection
used actual serialized-F32 full-model validation correct count, then lower NLL,
then lower Brier, then larger alpha. Every grid candidate passed the fixed
numerical acceptance rule. The selected alphas were 1e-8, 1e-8 and 1e-9.
[All 45 validation records](run/fit_receipt.json)

Each selected alpha was refitted on all training rows. Binaries, F64 geometry,
edit domains, all validation records and runtime/source identities were sealed:

    candidate_seal.json SHA256
    1e3a939694db8d6a3f36d568eb7708c0b5bcedd2d7f790c5fc119332925cc578

The evaluation command verified those identities and created an exclusive
[test-access marker](run/test_access_started.json) before reading test rows.
Only one formal evaluation was executed. It covered all predetermined candidates
and arithmetic diagnostics; no parameters, temperature or selection rule were
changed afterwards.

## Preservation and numerical findings

All three candidates change exactly 490 F32 words in [2174,2664). The first
8,704 bytes remain identical, with SHA256:

    0ac258c0df6834232e012c8be0617e26394eeb5bdab1ca2d97557ad858f63208

The exact word patches reproduce each candidate and their inverses restore every
original byte. These are immutable offline artifact checks, not live adoption
or a runtime acceptance certificate.
[Exact edits and norm measurements](run/edit_domains.json)

| Head | Head L2 norm | Raw parameter minimum | Raw parameter maximum |
|---|---:|---:|---:|
| Original | 54,209.671 | -19,673.232 | 22,486.492 |
| Earlier ridge | 14,084.058 | -5,879.041 | 6,067.013 |
| Earlier CE | 28,745.079 | -14,403.025 | 10,959.159 |
| Primary LDA | 441,026.209 | -166,723.844 | 151,394.797 |

The primary LDA delta norm is 393,648.204. Preserving the edit mask does not imply
that this large change meets a production owner or relative-norm admission rule.

For the primary head, the regularized covariance has condition number 223,958.7.
The normalized solve backward residual is 1.604e-17, far below the locked 1e-10
gate. Alpha is small, but the fitted within-class covariance is already positive
definite: its smallest unshrunk eigenvalue is 5.89705e-5. There was no hidden
pseudoinverse or adaptive eigenvalue floor.

The four predefined arithmetic views give:

| Arithmetic | Primary correct | Primary NLL | Seed-43 correct |
|---|---:|---:|---:|
| Standardized F64 | 3012 | 1.042085 | 3012 |
| Equivalent raw-feature F64 | 3012 | 1.042085 | 3012 |
| F32 parameters, F64 accumulation | 3012 | 1.041860 | 3010 |
| Complete F32 scalar model | 3012 | 1.041881 | 3009 |

Raw-feature conversion changes primary logits by at most 1.42e-10, providing a
check on the centering/bias derivation. F32 parameter quantization changes logits
by up to 0.01162; subsequent F32 execution contributes up to 0.06270 relative to
F64 accumulation of the serialized parameters. Actual F32 and standardized F64
predictions disagree on two primary examples, while their correct counts agree.
Seed 43 loses three correct predictions after quantization and F32 execution.

Numerical effects therefore exist and must be checked. They do not account for
the primary LDA head's 235-correct-example deficit relative to CE.

The complete original-model test output again matched the frozen Rust reference
hash exactly:

    cd6ae86eb645f766f369b1eb0ea675a6e3c1f9cf17de91e94b55662ff7096abb

Every candidate and comparator produced identical encoder features. Candidate
execution was through the complete independently reproduced C scalar forward;
this round did not compile and execute each edited model in current Rust or GPU
code.

## Retention and the location of failure

Against the original head, primary LDA corrects 218 errors and breaks 86 old
successes, retaining 97.0139% of the originally correct examples. Its paired
accuracy gain is 3.7736 percentage points, with a descriptive 2,000-resample
95% interval [2.8016,4.7170] points and exact McNemar p=2.2402e-14.

Against fixed CE, it corrects 48 CE errors but breaks 283 CE successes. The
accuracy difference is -6.7181 points, with interval [-7.6615,-5.6604] and
McNemar p=1.1004e-41. The example-level intervals do not correct for writer
clustering, historical test exposure or the history of hypothesis selection.

Aggregate accuracy also hides class regressions. Digit 1 falls from the original
54.40% to 48.90%, while fixed CE reaches 80.49%. Digit 5 reaches 64.48%, versus
CE's 86.87%. These are observations from the already recorded evaluation, not
additional candidate searches. The wider NLL deterioration is consistent with
confidence errors under the fitted generative model, but this experiment does
not identify a unique causal distributional defect.

The CE comparator is an explicit feasible readout in exactly the same 490-word
parameter space with exactly the same frozen features. Consequently, this
particular LDA-to-CE gap is not an impossibility imposed by the available head
dimension. It demonstrates a limitation of the tested statistical construction
and selection protocol within that space.

## Structural limits

All 7,494 training feature vectors are bit-distinct. The exact-collision check
therefore found zero conflicting-label groups and gives only the trivial 100%
deterministic-readout accuracy upper bound. It does not prove linear separability
or exclude state aliasing on other trajectories.

The earlier exact augmented-feature rank-49 witness remains relevant: requiring
all previous real-affine logits to remain equal forces the 49-by-10 head delta
to zero. Classification preservation is a weaker requirement, and F32 execution
is not a globally real-affine map.
[Earlier rank and protected-edit evidence](../wsp_pen_readout_audit_20261204/protected_head_results.json)

Allowing arbitrary class-specific Gaussian covariances is not automatically
another edit within the same affine interface. A general QDA pairwise score has
Hessian -(Sigma_k^-1-Sigma_j^-1), whereas any existing pairwise head score has zero
Hessian. Equality on an open subset of R^48 requires those quadratic differences
to vanish. An unrestricted quadratic feature basis has 1,176 quadratic terms
plus 48 linear terms and an intercept per class, rather than the present 49.
This is a conditional interface limitation, not a proof about the actual
lower-dimensional physical feature manifold; no QDA model was fitted or tested.

## Complete measured cost

The entire fit child process took 3.01755 seconds, and the single evaluation
child process took 2.32175 seconds, totaling 5.33930 seconds. These outer
measurements include Python startup, imports and final receipt writes.
[Fit timing](run/fit_process_timing.json) ·
[Evaluation timing](run/evaluation_process_timing.json)

| Recorded scope | Seconds |
|---|---:|
| Full training-feature replay and equality check | 0.10761 |
| All three selection passes, including statistics | 1.15057 |
| Of those: all 45 linear solves | 0.01489 |
| Of those: all 45 complete validation forwards | 1.02175 |
| Three final refits and their edit-domain checks | 0.08087 |
| Six complete official-test forwards | 0.29037 |
| Arithmetic diagnostics and paired statistics | 0.39723 |

The scopes overlap as indicated and must not be added twice. Approximately
1.4 seconds of imports occurred in each separate process. Source acquisition,
method development, report writing and tool interactions are outside these
timing measurements.

For context, primary LDA's selection/refit/test-forward scopes were
0.37552/0.05527/0.04846 seconds. The earlier fixed CE run recorded
1.96126/1.33888/0.04931 seconds for corresponding named scopes. Those are
historical measurements, not an interleaved hardware comparison; the validation
arithmetic and total workloads also differ. No production speedup ratio or
quality-adjusted NDU advantage is claimed.

## Evidence boundaries and reproduction

The official test cohort has already been observed repeatedly. This round held
it out of the new fitting and hyperparameter choice, but it is not fresh blind
evidence. The frozen encoder also previously used the original training
population, including the rows used here for internal validation. No conclusion
establishes trading profit, all-task noninterference, a global NDU optimum, or a
replacement for full-network learning.

The package contains the fixed plan, implementation, three candidate binaries,
F64 fit geometry, all validation receipts, seal, exact patches, one evaluation,
and measured costs. Seeds 17 and 29 intentionally retain duplicate candidate
binaries as evidence of the duplicate selection outcome.

Prepare a separate source working directory using the earlier qualification's
input helper, pinned repository fixtures, scalar C source and feature probe.
Also copy its two fixed CE/ridge comparator binaries. This keeps all published
plans and receipts unchanged. With that source prepared at /tmp/hepta-pen-inputs,
run a new reproduction into a fresh output directory:

    OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 \
      python lda_experiment.py fit \
      --source-directory /tmp/hepta-pen-inputs \
      --run-directory /tmp/hepta-pen-lda-reproduction
    OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 \
      python lda_experiment.py evaluate \
      --source-directory /tmp/hepta-pen-inputs \
      --run-directory /tmp/hepta-pen-lda-reproduction

The published run directory is already sealed and consumed. The code refuses
to overwrite it or to make a second formal evaluation in that directory.
Reproducing the fixed experiment is not permission to adapt candidates using
this already exposed test cohort.
