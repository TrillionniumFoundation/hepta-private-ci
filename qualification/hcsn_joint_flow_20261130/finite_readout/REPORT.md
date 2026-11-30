# Sixteen finite readout updates on spoken-digit boundary features

An algebraic readout can be refined using class residuals and a fixed, cached matrix. We measured this intermediate option between one ridge fit and a numerical optimum of multinomial logistic regression. Across float, two-bit and eight-bit transmission, development-set selection chose 16 updates from candidate budgets 0, 1, 2, 4, 8 and 16. At eight bits the output block reached 2,100/2,200 held spoken digits with cross-entropy .13674. A calibrated direct fit reached 2,085/.18054, while the solver reaching the specified gradient tolerance on the regularized convex objective reached 2,092/.15813. The reference models use the same frozen first-passage features. This is an early-stopped linear-head algorithm with a different statistical regularization path.

## Update and proof

Let X have centered rows, W be the class weights, b the unpenalized intercept, Y the one-hot labels and P the current softmax probabilities. Fit ridge first and multiply its scores by a single positive scale fitted using only that fit's own data. The common per-class score offset is immaterial; center class coefficients. For the sum of cross-entropies plus $\lambda\lVert W\rVert_F^2/2$, compute

$$
D_W=(X^\top X/2+\lambda I)^{-1}[X^\top(Y-P)-\lambda W],
\qquad D_b=2\,\mathrm{mean}_i(Y_i-P_i).
$$

For one sample the softmax Hessian is $H=\mathrm{diag}(p)-pp^\top$. For a class direction h, $h^\top Hh$ is the variance of the corresponding class coordinate under p, at most $\mathrm{range}(h)^2/4\le\|h\|_2^2/2$. Centering X removes the cross term in the resulting global quadratic upper bound on the objective. The displayed update minimizes this bound, hence a unit step descends, strictly unless the gradient vanishes. The same Cholesky factor is reused at every iteration. We additionally minimize the actual convex scalar objective along the update over [0,64], which includes unit length. The derivative uses cached $XD_W+D_b$ and softmax, and a scalar safeguarded solve finds the minimum. All recorded training objectives were monotone. This is an application of classical multiclass global-curvature optimization, using explicit supervised residual gradients. No gradients are sent to the frozen encoder. [Böhning, Annals of the Institute of Statistical Mathematics, 1992](https://doi.org/10.1007/BF00048682)

Every candidate uses the same 5,280 source fit utterances, 1,320 source validation utterances and original held 2,200 utterances as the neighboring convex-head benchmark. All three positive penalties and six budgets entered validation, with an additional scalar temperature fitted there for scoring. We then refitted the chosen budget and penalty on all 6,600 training utterances and applied its selected scale unchanged. Conditioning and training duration therefore differ from those of an uncalibrated ridge or a fully solved fixed-penalty objective. The speech corpus comprises 66 development and 22 held speakers. [Official corpus documentation](https://www.archive.ics.uci.edu/ml/machine-learning-databases/00195/documentation.html)

| Transmission | Direct ridge, correct and CE | Source-selected 16 updates, correct and CE | Fully solved logistic head, correct and CE | All-budget selection and finite refit, seconds |
|---|---|---|---|---:|
| Float64 | 2,085 / .17815 | 2,098 / .13649 | 2,093 / .15736 | 2.045 |
| 2 bits | 2,016 / .28533 | 2,023 / .22324 | 2,067 / .16825 | 1.545 |
| 8 bits | 2,085 / .18054 | 2,100 / .13674 | 2,092 / .15813 | 1.553 |

The selected penalty was .01 in all three finite-update runs. The fully solved classifier at two bits selected penalty 1, with substantially better recognition and probability loss than the finite update. At eight bits, fixed 1, 2, 4, 8 and 16 updates yielded 2,083, 2,081, 2,085, 2,092 and 2,100 correct respectively. The eight-update checked cost including its three-penalty search was 1.019 seconds and CE .15135. The source validation preferred 16, the largest budget examined. A better held score at 16 iterations with finite validation selection does not contradict optimality on a specific regularized training objective. The held results reflect statistical generalization, differ with quantization and are from one public task. No claim of an optimal training duration or architectural superiority follows.

CPU costs charge timed source features, candidate fitting, calibration, the entire source budget search and a refit for the selected method. They exclude file parsing, speech resampling and held scoring. Each run used one BLAS thread; float and two-bit runs could share the host. These small timings quantify an output block only. One ridge solve remains faster and each further update carries computation.

## Reproduce

Use compare.py in the adjacent convex-head experiment to write the cached floating-point five-knot features. The code rounds them internally at the requested precision and repeats the same source partition.

```sh
OPENBLAS_NUM_THREADS=1 python fit_head.py ../convex_speech /tmp/spoken-boundary-cache.npz float
OPENBLAS_NUM_THREADS=1 python fit_head.py ../convex_speech /tmp/spoken-boundary-cache.npz 2
OPENBLAS_NUM_THREADS=1 python fit_head.py ../convex_speech /tmp/spoken-boundary-cache.npz 8
```

The stored NPZs hold selected readout weights and training normalization. Results JSON includes losses at every update, validation selection, per-budget population scores and source and weight hashes.
