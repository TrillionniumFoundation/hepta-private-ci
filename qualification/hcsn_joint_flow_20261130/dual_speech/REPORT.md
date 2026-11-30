# What the actual equity and put channels contribute on real speech

On the official UCI Spoken Arabic Digit test split, a frozen encoder with three first-passage horizons plus He–Xiong equity and a true common-wall put achieved 2,117 correct classifications out of 2,200. Supplying five first-passage probabilities of the same fixed diffusion gave 2,100. Supplying the same three probabilities plus the normalized margin and its square gave 2,120. The finance pair achieved held cross-entropy .10703, compared to .13674 for five passage probabilities and .10776 for the ordinary polynomial pair. Access to two extra coordinates explains a meaningful improvement over three horizons alone. Within this stationary operating range, ordinary nonlinear functions of margin supply comparably useful information.

The input has 13 MFCC tracks, split into four successive time windows with four resampled frames in each. Every track/window defines a four-atom equally weighted population of log margins in [.01,.56]. The five outputs per group are aggregated across its four atoms and rounded to eight bits. All nine arms send 260 scalar slots; the three-horizon-only control zeroes two of the five. All arms see the same 6,600 training utterances and 2,200 held utterances from distinct speakers. Each head uses the same 80:20 within-source selection of three penalties and six finite-update budgets, calibration and full refit. The speech feature scripts, exact input transforms and hashes allow a reader to reproduce each of the 18 reported direct/finite predictions. Neither individual spike times nor physiological firing labels are observed in this speech application. [Bedda and Hammami's dataset](https://archive.ics.uci.edu/dataset/195/spoken%2Barabic%2Bdigit) · [Speakers and sample order](https://www.archive.ics.uci.edu/ml/machine-learning-databases/00195/documentation.html)

## Stationary shape, fixed scale

Three-horizon arms use crossing probabilities at model times .01, .1 and 1. Five-horizon arms use the five geometric knots from .01 to 1. The price arm transmits the finite-maturity stationary equity from He and Xiong (2012), including the endogenous rollover cash flow, and the separately issued true perpetual American put exercising at the same wall. We evaluated equity by batched Gaussian moments of the half-line Green function. On 512 randomly or uniformly spaced margins the largest absolute difference from the pinned scalar implementation was $9.85\times10^{-13}$ currency units; the batched same-wall puts agreed exactly with the scalar checks. The Table I wall in these calculations was 67.4415153906. Only the neural encoding normalizes each price using its known extrema on the specified margin interval. The original journal paper supplies the equity, bond and first-passage law. The supplementary put uses $Q=B_0e^{-\gamma x}/\gamma$ for the positive margins here. [Original model, equations (5)–(12) and Appendix A](https://www.princeton.edu/~wxiong/papers/rollover.pdf)

| Five slots per group | Direct correct / 2,200 | Direct CE | Finite-update correct / 2,200 | Finite-update CE |
|---|---:|---:|---:|---:|
| Three passage probabilities, two zero slots | 2,060 | .20991 | 2,087 | .14879 |
| Five passage probabilities | 2,085 | .17995 | 2,100 | .13674 |
| Three probabilities, normalized margin and square | 2,092 | .16216 | 2,120 | .10776 |
| Three probabilities, original equity and common-wall put | 2,091 | .16183 | 2,117 | .10703 |
| Five Chebyshev moments of normalized margin | 2,102 | .14834 | 2,103 | .11443 |

For the finite-update heads, the stationary price pair correctly classified 40 utterances that the three-probability control missed; the control recovered 10 of the price arm's errors. Against five probabilities the two respective counts were 29 and 12. Against probabilities-plus-powers the counts were three and six. Those paired counts concern correctness changes; cases where both classifiers are wrong can still receive distinct predictions.

There is an algebraic interpretation. For a known four-point *equal-mass* population, the first four power sums of the normalized margins determine their multiset exactly. Newton's identities recover the four coefficients of the monic polynomial with those margins as roots. Four Chebyshev moments carry equivalent noiseless information because Chebyshev polynomials through degree four are an invertible triangular change of polynomial basis when total mass is known. All functions of margin averaged over the group, including these two prices, can therefore be determined from four suitable real-valued moments. This does not make their linear classifiers equivalent: roots, distributional transformations, quantization and noise affect numerical conditioning and the shape accessible to the head. Nor does it recover within-group frame order or an unrestricted distribution. The fifth Chebyshev moment and the probability-plus-polynomial comparison give implementation controls for this distinction.

## A layer with an input-dependent endogenous wall

For each frame and coefficient j add a second input, the next standardized MFCC cyclically, through $s=.75+.5\,\mathrm{sigmoid}(z_{j+1})$. Scale aggregate principal P and coupon C by this factor; set the underlying $V=sB_0 e^x$. Financial homogeneity gives the exact frozen-contract boundary $sB_0$, equity $sE_0(x)$ and put $sQ_0(x)$. We verified 128 independently repriced contracts. Maximum absolute discrepancies for wall, equity and put were $7.11\times10^{-14}$, $8.33\times10^{-13}$ and $1.78\times10^{-14}$. The input-dependent wall transmits the second MFCC transformation exactly up to a constant factor. Pricing future time-varying contract parameters would require specifying their dynamics; these trials report instantaneous conditional prices.

All four alternatives below receive the *same* second input and the same three passage probabilities. With $u=(x-.01)/.55$, the ordinary wall-plus-margin arm adds $s,su$. The two-polynomial arm adds $su^2,s(1-u)^2$. For the finance arms we normalize over the known ranges of x and s before quantization; the scripts specify each bound.

| Two extra transmitted channels | Direct correct / 2,200 | Direct CE | Finite-update correct / 2,200 | Finite-update CE |
|---|---:|---:|---:|---:|
| Scaled equity and full put | 2,088 | .16177 | 2,115 | .12017 |
| Wall and full put | 2,095 | .15451 | 2,117 | .11673 |
| Wall and scaled raw margin | 2,094 | .14895 | 2,120 | .11058 |
| Two scaled polynomial features | 2,093 | .15782 | 2,123 | .11225 |

The scaled polynomial arm recovered eight additional correct test utterances over the scaled finance pair; there were zero correct finance-only cases in this comparison. The directly transmitted wall plus put and the scaled equity plus put exchanged eleven versus nine independently correct cases. Switching from the stationary prices to the input-scaled full pair changed CE from .10703 to .12017. These measured comparisons leave room for other physical settings, learned couplings, recurrent populations and spike-prediction tasks. They establish no unique benefit of this currency-like scale or of using financial prices as two features on the tested speech labels. The supervised choices used a previously known public test corpus, and no new architecture or kinetic parameters were optimized in this study.

The source validation selected 16 readout updates except in the wall-plus-put arm, which selected eight. These are frozen-feature experiments using the earlier finite globally descending output-block routine. Feature-build and update times for all arms are stored with the results; several runs shared CPU resources, so we make no relative pricing-throughput claim from those timings. All supplied weight files have been reloaded and their official decisions reproduced.

## Reproduction

The comparison program takes the preceding convex and finite-update study directories, the pinned UCI archive, the original pricing.py and the separate put_pricing.py. All source and kernel hashes are checked. The chosen arms are named in the two protocol files and the command's help.

```sh
OPENBLAS_NUM_THREADS=1 python dual.py /path/to/convex_speech /path/to/finite_readout /path/to/spoken_arabic_digit.zip /path/to/pricing.py /path/to/put_pricing.py cdf3_prices
OPENBLAS_NUM_THREADS=1 python verify.py /path/to/convex_speech /path/to/spoken_arabic_digit.zip /path/to/pricing.py /path/to/put_pricing.py
```

The verification command expects all nine arms' saved outputs. The raw MFCC archive is not redistributed. The reported labels/predictions and research outputs use the public official split; the source data license is CC BY 4.0.
