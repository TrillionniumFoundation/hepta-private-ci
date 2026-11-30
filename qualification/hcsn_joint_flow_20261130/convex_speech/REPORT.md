# Strong fixed-feature control for direct speech readout training

On the UCI Spoken Arabic Digit speaker-disjoint split, directly fitting the final multiclass head is fast. Multinomial logistic optimization on the identical first-passage features recovers additional recognition accuracy and better probability scores. At eight-bit transmission the fully solved comparison gained seven correct utterances out of 2,200 and reduced cross-entropy by .0224. At two bits the gain rose to 51 correct utterances and .1171 in cross-entropy. All six stored heads were reloaded and checked against the per-example prediction digests.

The experiment uses the published HCSN speech packet protocol. Thirteen standardized MFCC tracks at 16 resampled frames produce four consecutive time bins by thirteen coefficients. Each of the 52 bins is a four-atom population of active log margins, $x=.01+.55\,\mathrm{sigmoid}(z)$. The five input features per bin are expected first-hit CDFs at geometric times from .01 to 1 under $\mu=.08-.02-.23^2/2$ and $\sigma=.23$. Quantization takes nearest equally spaced levels in [0,1]. These are fixed hand-constructed temporal features. They do not measure physical spike times. The source contains 6,600 utterances from 66 people and the official held partition contains 2,200 utterances from 22 different people. [UCI dataset](https://archive.ics.uci.edu/dataset/195/spoken%2Barabic%2Bdigit) · [Original speaker split](https://www.archive.ics.uci.edu/ml/machine-learning-databases/00195/documentation.html)

## Identical feature and tuning budgets by design

Both head families used the same 5,280 development utterances, then selected one of three weight penalties (.01, 1, 100) by positive-temperature-calibrated cross-entropy on the same 1,320 within-training utterances. The temperature itself was fitted only on those 1,320 labels. The chosen head was refitted on all 6,600 development examples and scored on the 2,200 official held examples with the selected scale. All trials and stopping diagnostics are saved. Repeated examples from the same development speaker can occur on both sides of the tuning split. No official held speaker occurs in training. The public held corpus had already been used to evaluate earlier HCSN methods.

Ridge regression solves the penalized one-hot squared-error normal equations once for each tested setting. Multinomial logistic regression minimizes average cross-entropy plus $\lambda\|W\|_F^2/(2n)$ with a free intercept. A Cholesky change of variables uses $LL^\top=X_c^\top X_c+\lambda I$, whitened inputs $Z=\sqrt n X_c L^{-\top}$ and weights $W=\sqrt n L^{-\top}\Theta$. Its transformed quadratic penalty is $\tfrac12\mathrm{tr}(\Theta^\top\lambda L^{-1}L^{-\top}\Theta)$. This improves the gradient scaling of correlated horizon features. Evaluating the original and transformed objectives at the final estimates agreed within $2\times10^{-15}$ for every reported logistic fit.

The initial L-BFGS cap was 500 iterations. Iteration counts are reported for all candidates. In the first run the selected eight-bit and float fits reached gradient infinity norms $1.04\times10^{-5}$ and $2.09\times10^{-5}$. Along with other capped validation candidates they underwent Newton–CG steps with backtracking until the preconditioned-coordinate infinity norm was at most $2\times10^{-8}$. Every selected and validation model in the final artifacts met this tolerance. The selected two-bit head reached it after 225 L-BFGS iterations. The final eight-bit head had norm $7.34\times10^{-10}$, and the float head $8.69\times10^{-10}$. Polishing changed the eight-bit score from 2,093 to 2,092 correct while decreasing its cross-entropy from .15837 to .15813. This shows why the iteration cap and numerical first-order stationarity warrant separate reporting.

## Matched official test results

| Deployed probabilities | Head | Correct / 2,200 | Cross-entropy | Multiclass Brier | Feature extraction, complete tuning and refit |
|---|---|---:|---:|---:|---:|
| Float64 | Direct ridge | 2,085 | .17815 | .08172 | .541 s |
| Float64 | Logistic | 2,093 | .15736 | .07472 | 17.313 s |
| 2 bits | Direct ridge | 2,016 | .28533 | .13025 | .552 s |
| 2 bits | Logistic | 2,067 | .16825 | .08663 | 6.527 s |
| 8 bits | Direct ridge | 2,085 | .18054 | .08311 | .565 s |
| 8 bits | Logistic | 2,092 | .15813 | .07489 | 21.204 s |

At eight bits 56 clips were right only for logistic and 49 only for ridge. At two bits those counts were 85 and 34. These paired outcomes apply to the shared finite test set. The table measures local one-thread CPU wall times with the timed source feature calculation charged to each fit. It includes optimization or linear solves for all three choices, selection-temperature optimization, and the final refit. Archive parsing, resampling, and official test scoring are excluded. Float and two-bit replays could run concurrently; individual numerical wall-clock estimates are host-dependent. All models are small. The comparison addresses the terminal mapping on this specific 260-component representation.

Earlier short-schedule tests found calibrated direct ridge outperforming two epochs of joint upstream log-margin gain and readout training at eight bits. Giving the same frozen features a stronger iterative readout changes the quality ranking. Direct local fitting yields lower elapsed time; the more extensively optimized logistic classifier produces the best held cross-entropy of these two terminal algorithms in all three precisions. This comparison does not establish a Pareto improvement over strong gradient methods, a universal speedup over BP, or a new end-to-end general-purpose encoder. A different tuning grid or optimization stopping rule can change the cost–quality tradeoff.

## Reproduction

The source input is Mouldi Bedda and Nacereddine Hammami's UCI Spoken Arabic Digit archive, licensed CC BY 4.0, SHA-256 3c8c83404289c49631605421830872be337d92d887e61798385aacbe9423010d. The script streams raw source rows and prepares a temporary feature cache. The six NPZs contain readout weights, intercept, temperature and training normalization only.

```sh
OPENBLAS_NUM_THREADS=1 python compare.py cache /tmp/spoken-boundary-cache.npz --archive /path/to/spoken_arabic_digit.zip
OPENBLAS_NUM_THREADS=1 python compare.py float /tmp/spoken-boundary-cache.npz
OPENBLAS_NUM_THREADS=1 python compare.py 2 /tmp/spoken-boundary-cache.npz
OPENBLAS_NUM_THREADS=1 python compare.py 8 /tmp/spoken-boundary-cache.npz
OPENBLAS_NUM_THREADS=1 python verify.py /tmp/spoken-boundary-cache.npz
```
