# Independent review of the terminal-to-boundary argument

Reviewed on 2026-12-05 against `terminal_to_boundary.md` and the frozen `terminal_supervised_inverse.py` experiment. This is a read-only review of the argument and experiment correspondence; no experiment was rerun and neither source was edited by this reviewer.

## Verdict

The argument correctly distinguishes a newly defined, restricted first-passage output model from recovering the hidden parameters of an existing LLM. Its fixed-feature assumptions are explicit. The main derivations are consistent with the executed experiment. One expectation/square notation issue was identified, reported, and confirmed corrected in the latest inspected source. Proposed experiments must remain distinct from what the current script actually executed.

## Mathematical checks

| Topic | Review finding |
|---|---|
| Probability semantics | An independent exponential deadline converts the discounted first-passage transform into a Bernoulli event probability. This is precisely the correctly specified experiment's independently sampled hitting-time/deadline construction. It does not assert that the external logistic teacher follows that process. |
| Exact soft-target inverse | The map from drift to interior probability is a strictly increasing bijection. A supplied probability can be inverted; a single binary sample is not that probability. Exact fitting by a common linear drift family requires the transformed target to lie in the feature column space. |
| Finite hard-label estimator | The fixed-sample expectation of a finite-valued statistic is a finite-degree polynomial in the Bernoulli parameter. It cannot equal the inverse drift function for every interior probability because that function diverges at the endpoints. The statement does not exclude consistent estimators as sample count increases. |
| Per-label smoothing before inversion | Regressing transformed individually smoothed labels targets the expectation of the transformed label. It generally differs from transforming the conditional mean. The binary numerical counterexample and the asymmetry between logarithmic negative divergence and inverse-epsilon positive divergence follow from the stated formula. |
| Epsilon limit | The degeneration to probability one applies to the specific pipeline that transforms each smoothed label before averaging/regression. It is not a general failure of all smoothing or repeated-label probability estimation. The finite-class normalized support-uniform limit follows under the same pipeline and fixed class count. |
| Hard-label margin | Because the link is monotone, hard classification constraints are linear in the declared coefficients only with a fixed known feature matrix. This adds no classification-boundary capacity over the corresponding linear classifier and supplies no automatic probability calibration. |
| Probability bound | The derivative bound is valid: writing z=d*a gives z*exp(-z) at most 1/e, and the remaining denominator is at least sqrt(2*lambda*variance). |
| Cross-entropy bound | The Bernoulli KL upper bound by squared probability error divided by q*(1-q) is valid. A lower/upper prediction restriction is necessary for the stated uniform constant. Clipping toward an interval containing the true probability cannot increase binary cross-entropy, but excluding the true probability introduces bias. |
| Unknown common variance | Full rank of [Phi,a/2], positive variance, and exact realizability are necessary stated restrictions. If Phi is full rank, the added column must not lie in its column space. An arbitrary drift function can absorb variance changes, so unlimited representation freedom does not create identifiability. |
| Hidden cells and backbone | The mixture, product, and coordinate-change examples are explicitly confined to model classes that allow those transformations. The text does not use fixed features to claim that an unknown backbone, attention stack, reset policy, or circuit has been solved. |

## Confirmed notation correction

The Brier bound must use the **expectation of the squared drift error**, E[(mu_hat(X)-g(p_star(X)))^2]. Writing E[mu_hat(X)-g(p_star(X))]^2 is conventionally the square of the mean and would give an incorrect bound when positive and negative errors cancel. The surrounding derivation supports the former expression. The issue was reported to the parent; the latest inspected source now contains the squared error inside the expectation.

## Exact correspondence to the executed experiment

The experiment first aggregates repeated labels at each context and then applies the inverse to

\[
\widehat q=(k+1/2)/(m+1).
\]

It does **not** average g(epsilon+(1-2*epsilon)*Y) over individual labels. At m=1, its rule coincides with one particular per-label smoothing value, epsilon=1/4; that coincidence does not make the m>1 procedure the inconsistent pipeline in the theorem. With increasing independent repeats and an interior true probability, the aggregated frequency converges to that probability before inversion. Finite-sample transformation bias and model mismatch remain, as the experiment records.

The oracle-probability branch is a separate privileged reference. Exact teacher probabilities are used for that branch and for evaluation, never for the supervised inverse/NLS/BCE branches. Consequently the oracle result cannot be presented as learning from inputs alone or from a single target answer.

| Proposed material in the argument | Current execution status |
|---|---|
| External soft/probability-supervised bridge | Executed with the script's declared sinusoidal-interaction logistic teacher. This differs from the illustrative teacher formula in the proposal. |
| Repeated hard labels, uncertainty, inverse, forward NLS/BCE | Executed, with 64 contexts, recorded repetition budgets, and Bonferroni-adjusted Clopper–Pearson intervals. |
| Same-feature ridge probability head / alternate logit head | Not included in this script. Its existing baselines are first-passage-model NLS and BCE, not every baseline listed in the proposal. |
| Per-label inverse constant-probability epsilon sweep | The text supplies a mathematical counterexample; the script does not execute that separate sweep. |
| Two-cell hidden-mixture intervention experiment | Not executed by the terminal-supervised script. The text's non-identifiability argument remains a theorem/counterexample. |
| Unknown variance from hard terminal labels | Not executed here: variance is known and fixed. Earlier analytic-q experiments and the new rank argument do not constitute this missing binary-supervision experiment. |
| Probability/CE theoretical-bound values on heldout data | The script reports actual probability error and logloss. It does not numerically tabulate every theoretical upper bound in the argument. |

The proposal section already labels its experiments as proposed rather than run. A final report should retain that distinction instead of merging all proposed items into the completed-experiment list. None of these distinctions requires repeating the completed runs.

## Remaining external validity limits

The shared six-dimensional drift basis, known diffusion, fixed boundary distance, known discount, and repeated independent Bernoulli labels are substantive prior information. There is no hidden substitution of learned backbone parameters into a supposedly known matrix in the executed script, but that also means the script does not train an unknown backbone.

The external teacher's simultaneous intervals can correctly reject the chosen drift family. This is evidence against treating arbitrary terminal targets as automatically realizable. The correctly specified task's improving parameter error establishes a statistical inverse for the declared family, not recovery of arbitrary original LLM weights.

Natural-language task gains, actual checkpoint modification, hidden-cell credit assignment, autonomous circuit learning, real user transfer, privacy, WAN reliability, and consensus adoption remain outside these results. The argument states those limits appropriately.

