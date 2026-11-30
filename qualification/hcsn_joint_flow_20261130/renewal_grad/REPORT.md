# Exact physical sensitivities through both moving-wall, resetting layers

The full two-layer continuous packet encoder from renewal_stack is differentiable on each regular contact region. Its three parameters multiply sensory input, equity feedback, and put feedback in both layers. A neural response now trains an internal dynamical parameter, rather than only adjusting its affine output.

Let x be a starting margin after wall displacement, m a drift, w=σ√Δ, and c=exp(−2mx/σ²). At finite endpoint y write z₁=(y−x−mΔ)/w and z₂=(y+x−mΔ)/w. The killed transition mass is the difference at adjacent endpoints of H(y)=Φ(z₁)−cΦ(z₂). For a sensitivity direction, dc=−2c(x dm+m dx)/σ² and dH=φ(z₁)(−dx−Δdm)/w−dc Φ(z₂)−cφ(z₂)(dx−Δdm)/w. Use H(+∞)=1−c and dH(+∞)=−dc. Differentiate the first-hit CDF independently by its ordinary chain rule. For x<0, the full step is an instantaneous crossing and the transition/hit sensitivities vanish for perturbations confined to that branch. At exactly x=0 the one-sided derivative may differ. After every crossing integrate dp' = dp K+p dK+dr e_reset and dr'=dp F+p dF. Both the source and second layer propagate these derivatives through their drift feedbacks and interlayer messages. For a general many-parameter network the transpose of these operations gives the reverse-mode vector–Jacobian product. The supplied CPU reference computes forward-mode sensitivities since it fits three scalars.

The independent original process computes all primal probabilities with its original comparison code. Identical inputs and parameters gave maximum continuous-packet disagreement 8.89e-16. Across eight datasets and three basis directions, central finite differences of **that independent encoder** at step 1e-5 differed by at most 3.14e-10. Simultaneously perturbing an entire multivariate waveform in an independent seeded direction differed by at most 2.65e-11. The closest training state to a grid-wall coincidence was 7.65e-7. The probability map is continuous with possible kinks at a coincident margin/wall. A straight-through estimator is unnecessary for the continuous packets used here. Deterministic quantization requires a different objective or a specified estimator.

Use a common readout initialized by calibrated direct ridge. Freeze it and change only the three genuine internal drift/price feedback gains with one damped softmax Gauss–Newton update per dataset. All eight full trial steps satisfied a source-only Armijo rule. Seven training losses improved more than roundoff. ArrowHead's training-only calibration produced effectively uniform class probabilities, leaving negligible gradients. Test data never controlled the update or the allowed step. Each row comes from its own independent official split.

| Dataset | Test correct before → after | Test cross entropy before → after |
|---|---:|---:|
| ArrowHead | 110 → 110 | 1.09861 → 1.09861 |
| BasicMotions | 32 → 31 | 0.47302 → 0.46846 |
| GesturePebbleZ2 | 107 → 109 | 0.57037 → 0.53929 |
| GunPoint | 105 → 102 | 0.65497 → 0.65487 |
| ItalyPowerDemand | 936 → 951 | 0.24712 → 0.22034 |
| JapaneseVowels | 359 → 359 | 0.07101 → 0.07130 |
| PickupGestureWiimoteZ | 26 → 27 | 1.58009 → 1.57785 |
| RacketSports | 122 → 125 | 0.45452 → 0.44244 |

Pooled test decisions increased from 1797 to 1814 of 2124; 29 were corrected and 12 were lost. ItalyPowerDemand alone accounts for +15 of the +17, so this run supports the existence and trainability of the gradient, with limited evidence about broad task accuracy. Four accuracy counts rose, two stayed equal and two declined. One internal update uses gradients of all three physical parameters; it is not a BP-free alternative. All reports include the fitted gains, moment matrices, gradient, accepted step, original and adapted weights/predictions, original data digests, and checks. The scale and step count stay far below foundation-model training.

Run `python verify.py`. Fully reproduce with `python study.py DATA_DIR RENEWAL_STACK_DIR CONVEX_SPEECH_DIR DUAL_SPEECH_DIR ORIGINAL_PRICING_PY COMMON_WALL_PUT_PY DATASET --out RESULTS_DIR`. See renewal_stack and its eight original source hashes for encoder context.
