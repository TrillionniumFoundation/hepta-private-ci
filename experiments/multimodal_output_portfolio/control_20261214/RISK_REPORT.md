# Exact adjoints for a finite recursive entropic utility

Research scope, 2026-12-14. This document derives a nonlinear recursive-utility gradient before the associated frozen experiment runs. The state remains the previous sixteen-state joint-quality model; no real media or foundation model is generated.

## 1. What corresponds to the repository

[`recursive.rs`](../../../codex-rs/hepta-ndu/src/recursive.rs) implements a supplied scalar, zero-noise path in Q32: `U[k] = project(instant[k] + discount[k] * U[k+1])`. Its rounding, clipping, and pathwise inputs do not define a differentiable stochastic preference model. That implementation cannot be relabeled an entropic solver or a learned FBSDE.

[`generation_control.rs`](../../../codex-rs/hepta-ndu/src/generation_control.rs) separately registers `ExpectedValue` and `Entropic { risk_aversion }`. Its entropic action value is the certainty equivalent of successor continuation values minus a deterministic registered action charge. It optimizes deterministic action choices by backward induction. The constant-eta deterministic-policy oracle below has these mathematical semantics. Native byte-level conformance requires a separate actual comparison; the new Python learning experiment does not assert that comparison merely by importing the same name.

The broader [NDU specification](../../../docs/learning/NDU_FBSDE_SPEC.md) supports explicitly registered recursive-utility profiles and requires justified utility-to-parameter estimators. The present result supplies one finite-state, scalar, smooth, fixed-transition, fixed-preference special case. There is no learned endogenous preference process, fitted transition model, BSDE noise head, covariance estimation, or full Transformer weight derivative in this experiment.

## 2. Freeze the lottery that the risk operator evaluates

Fix an input context `c`, finite state `s`, remaining refinement horizon `h`, and its remaining resource budget. Let `g(s)` include the joint terminal utility and exactly one emission price. Refinement `a` has fixed charge `c_a` and kernel `K_a(s,s')`; these quantities are independent of the policy parameters. The horizon-zero value is `U_0(s)=g(s)`.

For a fixed risk-aversion coefficient `eta>0`, define the certainty equivalent

\[
 \operatorname{CE}_\eta(p,x)=-\frac1\eta\log\sum_i p_i e^{-\eta x_i}.
\]

Action values are

\[
 Q_h(s,0)=g(s),\qquad
 Q_h(s,a)=-c_a+\operatorname{CE}_\eta(K_a(s,\cdot),U_{h-1}).
\]

The primary **full-randomness** profile is

\[
 U_h(s)=\operatorname{CE}_\eta(\pi_\theta(\cdot\mid c,s,h),Q_h(s,\cdot)).
\]

Both the policy's sampled action and the environment's sampled successor lie inside this conditional risk operator. Costs are deterministic conditional on the sampled action, but action selection makes their realized path sum random. The policy must account for that randomness. The training objective averages the conditional `U_H(initial)` across contexts; it does not place the distribution of input contexts inside another entropic operator.

With constant eta, cash translation invariance and conditioning imply

\[
 U_H(s_0)=-\frac1\eta\log E_\pi\left[
 e^{-\eta\{g(S_\tau)-\sum_{k<\tau}c_{A_k}\}}\mid c,S_0=s_0\right].
\]

**Proof.** Put `M_h(s)=exp(-eta U_h(s))`. The recursion gives
`M_h=pi_emit exp(-eta g)+sum_a pi_a exp(eta c_a) sum_s' K_a M_(h-1)`.
Starting from `M_0=exp(-eta g)`, induction is exactly the conditional expectation of the exponential of the cumulative net return, including policy action draws and termination. QED. The experiment verifies this identity using a separate linear moment DP rather than reusing the centered certainty-equivalent computation.

For a fixed deterministic policy, policy randomness disappears and the recursion reduces to the entropic action evaluation used by the registered Rust profile. Since `CE(pi,Q) <= max_a Q_a`, an attaining deterministic action is optimal over all lotteries at a state. Monotonicity in successor values and backward induction therefore prove the finite entropic oracle's optimality. Nonconvex MLP training is not proved to attain it.

## 3. Exact local derivatives and the global adjoint

Define the risk-tilted action distribution

\[
 \widetilde\pi_h(a\mid s)=
 \frac{\pi_h(a\mid s)e^{-\eta Q_h(s,a)}}{
 \sum_b\pi_h(b\mid s)e^{-\eta Q_h(s,b)}},
\]

and, for each refinement, the risk-tilted successor distribution

\[
 \widetilde K_{h,a}(s,s')=
 \frac{K_a(s,s')e^{-\eta U_{h-1}(s')}}{
 \sum_zK_a(s,z)e^{-\eta U_{h-1}(z)}}.
\]

The action charge cancels from the within-action successor normalization; it remains in the tilted action distribution. For softmax logits `ell_(h,s,a)`, direct differentiation gives

\[
 \frac{\partial U_h(s)}{\partial\ell_{h,s,a}}
 =\frac{\pi_h(a\mid s)-\widetilde\pi_h(a\mid s)}\eta,
 \qquad
 \frac{\partial U_h(s)}{\partial U_{h-1}(s')}
 =\sum_{a\ne0}\widetilde\pi_h(a\mid s)\widetilde K_{h,a}(s,s').
\]

**Proof.** The derivative of `-log(sum pi_a exp(-eta Q_a))/eta` with respect to `Q_a` is `tilde_pi_a`. The softmax Jacobian is `d pi_b/d ell_a=pi_b(delta_ab-pi_a)`, giving the first displayed derivative. Applying the same certainty-equivalent derivative to each successor value and composing gives the second. The emit branch has no successor derivative. QED.

For the mean objective over `N` independent contexts, start each context's adjoint at
`lambda_H(s)=1{s=s0}/N`. Propagate backward in remaining horizon:

\[
 \lambda_{h-1}(s')=\sum_s\lambda_h(s)
 \sum_{a\ne0}\widetilde\pi_h(a\mid s)\widetilde K_{h,a}(s,s').
\]

The complete policy-parameter gradient is

\[
 \nabla_\theta J=\sum_{c,h,s,a}\lambda_{c,h}(s)
 \frac{\pi_{c,h}(a\mid s)-\widetilde\pi_{c,h}(a\mid s)}\eta
 \nabla_\theta\ell_\theta(c,h,s,a).
\]

This is an exact reverse derivative of the finite recursion. Its adjoint uses **risk-tilted** transition and action weights. It is not the physical state occupancy used in the previous expected-utility gradient. Physical occupancies still determine actual work and ordinary expected return; substituting the tilted adjoint into resource accounting would answer a different question.

All sums are finite; terminal utility is bounded; eta is fixed and positive; each kernel has mass one; the softmax is smooth. Consequently differentiation and finite summation commute. At finite logits every policy probability is positive, while zero transition probabilities remain zero under tilting. Shared network parameters across states and times are handled by summing all local logit derivatives before applying the MLP chain rule.

As `eta -> 0`, `tilde_K -> K`, and
`(pi_a-tilde_pi_a)/eta -> pi_a(Q_a-sum_b pi_b Q_b)`.
The adjoint then becomes ordinary occupancy and the gradient converges to the expected-utility formula. This is a limiting check; at finite eta the two gradients are different. The implementation uses centered `expm1`/`log1p` formulas to avoid cancellation in the explicit small-eta check.

## 4. A different valid convention: policy lottery outside the risk operator

One can instead register `U_h=sum_a pi_a Q_h`, with the same entropic successor action values. Then

\[
 \frac{\partial U_h}{\partial\ell_a}=\pi_a(Q_a-U_h),\qquad
 \frac{\partial U_h}{\partial U_{h-1}(s')}
 =\sum_{a\ne0}\pi_a\widetilde K_{h,a}(s,s').
\]

The local action derivative resembles an expected advantage, but the successor adjoint is still tilted. This profile treats the policy lottery linearly after conditioning on each action. It generally does not equal the full trajectory's entropic certainty equivalent. Both profiles agree for deterministic policies and have the same unrestricted deterministic oracle, but stochastic policy values and gradients differ.

For two deterministic action returns 0 and 1 with equal action probabilities and eta 2, the environment-only value is 0.5, whereas the full-randomness value is `-log((1+exp(-2))/2)/2`. This provides a diagnostic that would fail if an expected gradient or an action-exempt risk operator were silently substituted. Both derivative conventions receive finite-difference checks; only the full-randomness profile is trained.

## 5. What remains before this becomes a general NDU gradient

For any finite differentiable recursion `u_h=F_h(pi_theta,u_(h-1);fixed inputs)`, an exact discrete adjoint follows from its actual Jacobians. This generic chain-rule statement does not establish that a proposed continuous or stochastic NDU profile has those Jacobians, the needed state, or a well-posed solution.

The unresolved extensions include endogenous preference transitions, parameter-dependent kernels/costs, nonlinear drivers involving `U` and `Z`, differentiation through conditional covariance regression, implicit coupled forward/backward solves, multidimensional utility ordering, unsupported martingale representations, clipping/rounding interfaces, and state/history sufficiency. Each adds terms or assumptions. An implicit solve additionally needs differentiability and an invertible/stable linearized equation; a solver residual alone does not establish them. For the existing Q32 projection code, differentiating a smooth surrogate is not the derivative of quantized execution and requires its own approximation statement.

Constant eta is essential to the displayed full-path exponential identity. Time/state-varying eta defines a separate nested preference system and need not collapse to one terminal certainty equivalent. Static and dynamically consistent risk objectives must be distinguished, as in [Tamar et al., NIPS 2015](https://proceedings.neurips.cc/paper/2015/hash/024d7f84fff11dd7e8d9c510137a2381-Abstract.html). The report's claims stop at the finite constant-eta profile proved above.

## 6. Frozen experiment and interpretation

The frozen protocol uses eta 2, 48 new training contexts and 96 independent held-out contexts. All environment equations, quality utility, architecture and resource rules are reused without modification. Three fixed seeds are run from two preregistered initializations: the original random initialization, and the corresponding hash-pinned expected-policy checkpoint. These two groups are reported separately; no best initialization is selected using held-out results. Prior training used to construct the warm starts is retained and reported separately from new optimization time.

Each run uses 800 fixed Adam steps on the exact full-risk objective, with no entropy bonus, oracle labels, reward fitting or early stopping. The held-out contexts are generated only after all six runs finish. Central finite differences, the small-risk expected-value limit, full-path exponential moments, deterministic-policy convention agreement, modeled work distributions and one-time costs are checked. Unfavorable seeds, contexts and residual oracle gaps remain in the results.

<!-- MEASURED_RESULTS -->

## 7. Measured results

Status: **complete**. Earlier retained attempts: 0.

Protocol SHA-256: `cefaba5d58dbb2ad60003e847c90d843dbeec904585e5c73dcf76956e717da74`. Executed source SHA-256: `ef838d2905bc5ee386a62a192759ac1e31b587e7b55065dae8a8b9f1ea36a32d`.

### Held-out policies

The table shows every deterministic deployment policy and all baselines. Stochastic results and all per-context values are retained in RISK_RESULTS.json.

| Policy | Entropic utility | Entropic oracle gap | Expected net utility | Expected work |
| --- | ---: | ---: | ---: | ---: |
| entropic_oracle | 0.204142 | 0.000000 | 0.266177 | 4.7522 |
| entropic_myopic | 0.158919 | 0.045223 | 0.192592 | 4.0658 |
| expected_oracle | 0.203465 | 0.000677 | 0.266784 | 4.7937 |
| expected_myopic | 0.161482 | 0.042660 | 0.196571 | 4.1713 |
| uniform_including_emit | -0.021409 | 0.225552 | -0.008954 | 3.3616 |
| fixed_round_robin | 0.133072 | 0.071071 | 0.208437 | 5.0000 |
| prior_seed11_greedy | 0.189248 | 0.014895 | 0.252456 | 5.0000 |
| prior_seed29_greedy | 0.195051 | 0.009091 | 0.257902 | 4.8911 |
| prior_seed47_greedy | 0.193717 | 0.010426 | 0.256253 | 4.8620 |
| cold_seed11_greedy | 0.184573 | 0.019570 | 0.247436 | 5.0000 |
| cold_seed29_greedy | 0.186739 | 0.017403 | 0.246595 | 4.8086 |
| cold_seed47_greedy | 0.188129 | 0.016013 | 0.248099 | 4.9174 |
| expected_pretrained_seed11_greedy | 0.189803 | 0.014339 | 0.251709 | 5.0000 |
| expected_pretrained_seed29_greedy | 0.192453 | 0.011689 | 0.254252 | 4.9111 |
| expected_pretrained_seed47_greedy | 0.197007 | 0.007136 | 0.258278 | 4.7063 |

cold: across-seed mean greedy improvement over entropic myopic = **0.027561**, paired-context bootstrap 95% interval [0.019610628679969423, 0.03621139279595459]; fraction of contexts with a lower across-seed mean = 0.2812. This interval conditions on the three fitted policies.

expected_pretrained: across-seed mean greedy improvement over entropic myopic = **0.034168**, paired-context bootstrap 95% interval [0.02686735837817234, 0.04217192232478653]; fraction of contexts with a lower across-seed mean = 0.2188. This interval conditions on the three fitted policies.

### All prescribed training runs

| Initialization | Seed | Initial train CE | Final train CE | Wall seconds | Process CPU seconds |
| --- | --- | ---: | ---: | ---: | ---: |
| cold | 11 | -0.019839 | 0.187652 | 5.711 | 4.830 |
| cold | 29 | -0.021976 | 0.191728 | 5.958 | 4.882 |
| cold | 47 | -0.023157 | 0.192300 | 6.404 | 4.833 |
| expected_pretrained | 11 | 0.177473 | 0.186333 | 7.733 | 5.174 |
| expected_pretrained | 29 | 0.182444 | 0.188903 | 9.624 | 5.267 |
| expected_pretrained | 47 | 0.180638 | 0.193089 | 6.263 | 4.490 |

Finite differences cold_seed11_initial_full: passed=True, 32 checks, maximum absolute error 1.146e-12.

Finite differences cold_seed11_initial_environment_only: passed=True, 32 checks, maximum absolute error 9.504e-13.

Finite differences cold_seed11_final_full: passed=True, 32 checks, maximum absolute error 4.877e-12.

Finite differences pretrained_seed11_final_full: passed=True, 32 checks, maximum absolute error 3.668e-12.

### Structural checks

```json
{
  "full_path_identity_error": 2.498001805406602e-16,
  "deterministic_convention_error": 0.0,
  "small_eta_value_error": 1.1561405235949174e-09,
  "small_eta_gradient_max_error": 2.95696834205772e-10,
  "eta2_vs_expected_gradient_l2_difference": 0.01590842363801964,
  "full_risk_minus_environment_only_max": 0.0,
  "lottery_fixture": {
    "full_risk_value": 0.28310958475848635,
    "environment_only_value": 0.5,
    "full_risk_logit_gradient": [
      -0.1903985389889412,
      0.1903985389889412
    ],
    "environment_only_logit_gradient": [
      -0.25,
      0.25
    ]
  }
}
```


New experiment wall time: 42.685 seconds; process CPU time: 30.181 seconds. Prior expected-policy experiment: 27.032 wall seconds. Warm starts consume those pretraining artifacts and their training data; cold versus warm is not an equal-total-training-compute comparison.

Reproduction: `OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1 python risk_recursive_control.py`. Re-execution appends an attempt. All original learning files remain unchanged.

The measured claim is exact differentiation and finite-model policy adaptation under one fixed nonlinear recursive profile. Residual gaps, policy-lottery effects, local optimization failures and unfavorable contexts remain results. No general NDU/FBSDE, full-model learning, physical latency bound, or four-modality media-quality conclusion follows.

## 8. Interpretation of unfavorable results

Risk-aware adaptation is not uniformly better than the corresponding expected-policy checkpoint. For greedy deployment, the warm-start changes in held-out entropic utility are `+0.000555421`, `-0.002598114`, and `+0.003290060` for seeds 11, 29, and 47 respectively. Their mean improvement is only `+0.000415789`. In particular, seed 29 loses held-out utility despite optimizing the intended differentiable objective. All three cold-start policies also underperform their respective previously trained expected-policy checkpoints on these new held-out contexts. The different training contexts, objective and iteration counts prevent an equal-data or equal-compute causal attribution.

The improvement over the entropic myopic baseline therefore demonstrates useful finite-horizon learning in this registered model; it does not establish a general benefit from replacing expected-utility training. The expected-utility Bellman oracle itself attains entropic utility `0.203465157`, only `0.000677088` below the entropic oracle on these contexts. The registered environment offers a relatively small gain from changing the unrestricted oracle's preference profile. Neural approximation and optimization gaps remain substantially larger.

Greedy extraction is also a separate deployment choice. Warm-start seed 11 has entropic utility `0.189994782` under its learned stochastic policy and `0.189803122` after taking each local argmax. There is no theorem that replacing every sampled action by the largest policy probability improves the risk objective of an arbitrary fitted network. The deterministic oracle theorem concerns maximization of correct continuation action values, which is a different operation.

## 9. Restricted connection to the continuous NDU driver

This section is an analytical connection added after the frozen numerical run; it changes neither its protocol nor results. Under a Brownian filtration with the required martingale representation, bounded terminal payoff `G`, fixed eta, and bounded adapted running reward `r`, define

\[
 U_t=-\eta^{-1}\log E[\exp\{-\eta(G+\int_t^T r_s\,ds)\}\mid\mathcal F_t].
\]

Apply Ito's formula to the logarithm of the positive martingale
`M_t = E[exp(-eta (G + integral_0^T r_s ds)) | F_t]` and subtract `integral_0^t r_s ds`. Writing its martingale coefficient as `Z_t` gives

\[
 dU_t=(-r_t+\tfrac\eta2\lVert Z_t\rVert^2)\,dt+Z_t\,dW_t.
\]

Thus, in the specification's sign convention `dU=-f dt+Z dM`, a Brownian entropic profile has `f=r-(eta/2)||Z||^2`. For a continuous martingale with covariance rate `Q_t`, the quadratic term becomes `(eta/2) Z_t Q_t Z_t^T`; it cannot be replaced by `||Z||^2` without an identity-covariance or correctly whitened convention. This identifies one scalar quadratic driver under additional representation and integrability conditions. It does not identify the specification's general learned `f_phi`, endogenous preference dynamics, or its quantized implementation.

The finite experiment instead computes exact discrete conditional exponential sums. It does not numerically solve this continuous BSDE, estimate a `Z` head, or prove a discretization limit. Sampled actions and quality transitions are discrete jumps; a continuous jump extension requires the corresponding jump compensator/exponential terms and cannot be justified by inserting those processes into the Brownian quadratic driver.
