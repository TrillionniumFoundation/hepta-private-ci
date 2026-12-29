# Recursive NDU law VJP: actual qualification and preserved launcher failure

V2 completed all 128 fixed checks, including 75 finite-difference directions. The scientific source and test menu are unchanged from V1. V1 stopped before its scientific entry because the launcher assumed that Python's built-in math module had a file path; its original failure is retained.

## Differentiated quantity

For the single-node implicit equation
\[
 H(V)=m-\beta\Delta(S-1)+k,\quad
 H(V)=(1+\Delta\rho)V+\Delta\lambda\log\cosh V,
\]
\[
 m=\sum_jp_jY_j,\qquad
 S=\sqrt{1+\sum_jp_j(Y_j-m)^2/\Delta},
\]
the local VJP includes continuation values, probability-simplex tangents, logits, additive reward, clock, discount, utility curvature, and risk weight.

The probability tangent can be represented by
\[
 \frac{\partial V}{\partial p_j}
 =\frac{Y_j-\beta(Y_j-m)^2/(2S)}{H'(V)}
\]
on zero-sum probability directions. The logit derivative uses its softmax pullback. Reward written as \(k=\Delta r\) contributes \(r\,d\Delta+\Delta\,dr\) exactly once.

Two separate three-node recursive trees share three scalar parameters. Their checks compare the complete shared-parameter VJP with independently reevaluated directional finite differences. This is a recursive chain-rule check, with synthetic parameters and no trained model.

## Fixed observed results

| Quantity | Actual |
|---|---:|
| Total checks / passed | 128 / 128 |
| Finite-difference directions | 75 |
| Largest absolute FD difference | 4.132350017727049e-11 |
| Independent node evaluations | 147 |
| Implicit / closed roots | 141 / 6 |
| H evaluations / bisection updates | 7,902 / 7,614 |
| Normal VJP returns / expected input rejections | 18 / 8 |
| Shared batch forwards | 7 |
| Synthetic forecast profiles | 4 |

The three shared-parameter FD absolute differences were 3.608502385787915e-12, 1.1531331445269188e-12, and 1.56979984566874e-12. Fixed FD acceptance uses 2e-7 absolute plus 2e-6 relative tolerance. V2 scientific wall time was 0.04113105699798325 seconds; it is not a training or backend performance comparison.

## Forecast-value inflation and calibration

The true law assigns probability one half to each continuation value 0 and -1. With \(\Delta=\rho=1,\lambda=0,\beta=1/2\), the true value remains \(-\sqrt5/8=-0.2795084971874737\).

| Predicted bad-event probability | Predicted NDU | True-law expected log loss | True-law expected Brier loss |
|---:|---:|---:|---:|
| 1/2 | -0.2795084971874737 | 0.6931471805599453 | 0.5 |
| 1/4 | -0.14743118397129212 | 0.8369882167858358 | 0.625 |
| 1/8 | -0.07581718041176122 | 1.1064864671521792 | 0.78125 |
| 1/16 | -0.0384699630180364 | 1.4185636216886761 | 0.8828125 |

Forecast-value ascent and proper-score correction point in opposite directions away from the true law. A learned forecast should therefore be calibrated from actual event outcomes and evaluated under the appropriate true objective. Freezing only a forecast head does not prevent a shared backbone from changing its probabilities. A utility-gradient stop at the law tensor needs to cover the complete forecast path.

The example is a declared synthetic law. It establishes the mathematical failure mode and validates the corresponding derivatives; it does not claim external calibration data or an empirical generalization result.

## Exact execution lineage

V1 job `1a2c1cea686-49c7-15de4` exited one before scientific execution. V2 job `1a2c1d7b253-49c7-15fdf` exited zero. Both were read through complete stdout/stderr EOF. V2 binds the built-in module identity, executable identity, and loaded-runtime file identities, and its source records agree before and after.

The complete result is `RESULT.original.json`. The original V1 stdout is retained separately. The full 633-row V2 trace, both source/deployment bundles, and both process records are saved in `Hepta_NDU_Law_VJP_V1_Failure_V2_Evidence_R343.zip` in the user's Library.

These local derivatives are an ingredient for the shared-encoder training and same-forward HIA bridge. Their qualification makes zero control-solver calls and zero model-training steps. Fixed-law optimization theorems require additional terms when the law, costs, or targets themselves depend on controls or trainable parameters.
