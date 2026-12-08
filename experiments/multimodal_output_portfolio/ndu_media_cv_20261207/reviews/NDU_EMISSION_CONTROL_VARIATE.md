# Keeping the delivered NDU objective while reducing Gaussian score noise

## Status and motivation

This is a new, explicitly post-training investigation. The frozen c1/b950 study is unchanged. Its complete 32-run review found generator clipping in all 512 joint-risk updates. That observation does not prove the estimator is biased or that a proposed replacement reduces variance. It motivates a same-snapshot comparison using the complete retained gradient population, without additional generation requests or optimizer steps.

The existing text Rao–Blackwell estimator integrates both terminal categorical draws. Its media likelihood ratio still multiplies a scalar risk by a high-dimensional raw Gaussian score. A historical risk mean reduces some noise but does not exploit smooth dependence of the restoration score on the pre-codec media. The proposed correction is conditional on the full realized generation prefix and only changes the terminal media estimator.

## The identity

Write H for the complete pre-emission information, including actions, core events, costs, original innovations and all information needed for the conditional transport Jacobian. Conditioning only on an abbreviated terminal-state value would not necessarily retain that Jacobian. Let L_H be its complete actor/global-event log score. Conditional on H, the raw media vector is

\[
Y=\mu_\theta(H)+\sigma\epsilon,\qquad \epsilon\sim N(0,I),\quad \sigma=0.035.
\]

The actual codec may be discontinuous, coupled across pixels and non-differentiable. Let F_theta(H,Y) be the exact text-RB expectation of `(exp(-2 R_service)-1)/2`, using the actual codec readback and the observer's original finite-precision four correctness-pattern values. Differentiating F at fixed Y differentiates its live text probabilities; it does not differentiate the codec.

Choose any sufficiently regular smooth proxy C_theta(H,Y). The proposed proxy computes the same general restoration formula on transformed continuous media, in float64, with exact two-head text probabilities. It is not substituted into the registered objective or reported as the actual delivered score.

For fixed H and fixed coefficients, Gaussian integration by parts gives

\[
E[C\,D_\theta\log p_\theta(Y\mid H)]
=E[\nabla_Y C\,D_\theta\mu_\theta(H)].
\]

The derivatives of H in the mean are included through the existing conditional state graph. Explicit parameter dependence of C through its text probabilities appears on both sides of the score/pathwise differentiation identity and cancels in the correction below.

Let `C_fixed` retain direct text-probability derivatives but detach sampled media values. Let `C_linked` use the exact same sampled raw Gaussian augmentation, reconstructed as `mu + stop_gradient(Y-mu)`, before sigmoid/tanh. Their numerical values agree. For a fixed coefficient lambda and the historical baseline b frozen before the batch, use the first-order surrogate

\[
\begin{aligned}
\mathcal S={}&F-\lambda C_{fixed}+\lambda C_{linked}\\
&+\operatorname{sg}(F-b)L_H\\
&+\operatorname{sg}\{F-\lambda C_{fixed}-(1-\lambda)b\}
\log p_\theta(Y\mid H).
\end{aligned}
\]

The expectation of the derivative of `-lambda C_fixed + lambda C_linked - sg(lambda C_fixed) log p` is zero. The other terms are the original exact text-RB gradient with valid predictable baseline subtraction. Thus this changes the estimator of the same ideal service moment, under the declared derivative/interchange and integrability assumptions. It does not require differentiating PNG, WAV or GIF and does not require their pixelwise factorization.

At lambda=0 the implementation returns the original text-RB graph exactly. At lambda=1 the terminal media coefficient is F minus C. Retaining the old risk baseline in this residual would usually reintroduce a large constant score term; instead its baseline is `(1-lambda)b`, which remains conditionally mean-zero. The actor/core prefix score must still use F-b. Replacing its coefficient with F-C would omit genuine prefix credit.

No coefficient is fitted on the comparison batches. The first new comparison fixes lambda=1 in advance. A later learned coefficient would require its own predictable or independent estimation protocol. There is no claim that every smooth proxy reduces variance.

## Necessary limits

The same continuous raw Gaussian augmentation must generate both the score and the proxy. Subtracting a raw-dependent proxy from a quantized-cell likelihood ratio would not satisfy this identity. A detached proxy also cannot provide the compensating transport derivative. Adding a pathwise proxy gradient without subtracting its matching likelihood-ratio contribution would generally be biased.

Conditional on a valid prefix, the chosen proxy is bounded and smooth in raw Gaussian coordinates, and its Gaussian integration-by-parts boundary terms vanish. Extending the identity across the full prefix distribution still requires the original core weak-gradient conditions, absolute integrability and interchange of the conditional integrals and derivatives. A second-moment bound and a variance advantage require separate evidence. The implementation specifically requires the registered constant sigma. If sigma becomes trainable, `mu + stop_gradient(Y-mu)` omits its derivative; a new transport and qualification would be necessary. The new loss also retains the original zero-valued trainable connection so the lambda=0 control can compare both gradient values and None-versus-zero semantics.

Floating-point subtraction/addition in the inherited sample transport can change its forward value by a rounding unit. Before any actual qualification, the new estimator fixes an absolute `1e-12` admission bound for the two scalar proxy values, records their original difference, and uses `C_fixed.detach() + (C_linked_raw - C_linked_raw.detach())` to retain the exact fixed forward value with the linked derivative. In real arithmetic this changes nothing; in floating point it makes the zero-valued correction explicit without asserting an exact finite-precision gradient theorem. Original sampled-byte hashes and initial/final RNG identities remain strict.

An independent scalar reference in `verify_media_cv_gaussian.py` integrates a five-bin discontinuous Gaussian codec, a parameter-dependent prefix event and two text probabilities. Its canonical expected-objective derivative uses analytic Gaussian bin masses, and its estimator moments use separate within-bin quadrature. Six predeclared parameter/baseline cases gave maximum correct-mean discrepancy `1.74e-17`; deliberately omitted or double-counted correction terms are distinguishable. Designed scalar variance ratios ranged approximately 0.26–0.60. These are mathematical fixture results, not measured Hepta-model variance or a roundoff certificate.

This is a first-order weak-gradient identity for the already-declared ideal fault-free service law. It does not prove exactness of a finite PRNG, floating-point transport guards, parameter-dependent numerical failure law, or gradients of physical runtime costs. The current custom core backward remains first order. The actual service objective, codecs, actor/global-event scores, anchor objective, complete batch policy and history all remain separately auditable.

## Implementation and evaluation contract

The new estimator is in `experiments/ndu_media_cv/source_work/experiments/multimodal_output_portfolio/joint_hepta_20261029/sampled_service_media_cv_v4.py`. All 95 files declared by b950 are copied byte-for-byte into a new package, and the original manifest is retained separately. The original source packages are untouched.

Qualification must verify the unchanged scalar objective/history values, exact owned sample and final RNG identity, lambda=0 reference equality, the correct score/pathwise identity on an independently integrated discontinuous scalar codec, failure rejection, and real four-modal replay. The full comparison will use all 36 frozen models and all 16 original five-budget gradient batches, or report incompleteness. It is a new post-hoc analysis of existing trajectories, not a new pre-registered superiority result. Full group Gram matrices and raw core gradients must be retained. Mean gradient estimates, empirical dispersion, paired differences and clipping frequency are distinct quantities; a lower empirical norm alone is not proof of a lower-variance unbiased estimator or better training.
