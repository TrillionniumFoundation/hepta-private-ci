# Conditional boundary crossings with shared noise

An HCSN cell can expose an event probability between two observed log safety margins. The interval can have a linearly moving log boundary and the two cells can share noise. The reference implementation returns the joint survival probability and its derivatives with respect to both margins at each end and to the noise correlation. This extends the earlier HCSN initial-value calculation, which integrates over the terminal state and fixes the correlation during differentiation. The construction is applicable to gap interpolation, retrospective event attribution, and model-generated endpoints. A causal forecaster that only has the initial state must average over its predictive terminal law. Conditioning on the true future endpoint changes the prediction task.

## Conditional operator

Fix the input contract and all diffusion coefficients for an interval of length T. In cell i, assume log V has constant drift and volatility σᵢ>0 and log B is affine over the interval. Write aᵢ, bᵢ for the starting and ending log ratios log(Vᵢ/Bᵢ), in units of σᵢ√T. Suppose the innovations are Brownian with instantaneous correlation ρ in (−1,1). Conditional on the four endpoints, the two margins have linear mean from a to b and a centered correlated Brownian bridge on unit time. Constant drift drops out. The result permits an affine prescribed boundary between observed knots. A boundary responding to unobserved intra-interval innovations needs a joint state model.

For two strictly positive endpoint vectors define α=acos(−ρ) and W(x) = ((x₁−ρx₂)/√(1−ρ²), x₂). This whitens the diffusion and maps the positive quadrant into the wedge of angle α. Put W(a)=(r,θ), W(b)=(s,φ) in polar coordinates and z=rs. The probability S that neither path crosses is the ratio of the absorbing transition density and the unrestricted transition density. With νₙ=nπ/α,

$$
S=\frac{4\pi}{\alpha}\exp[-z\cos(\theta-\phi)]
\sum_{n\ge1} I_{\nu_n}(z)\sin(\nu_n\theta)\sin(\nu_n\phi).
$$

The killed wedge expansion is classical. The bridge ratio, normalization by physical time, its correlation derivative, and the composition and reference checks specify this HCSN readout. If any endpoint is strictly outside the continuation region, return zero survival. At a generic face the continuation-side derivative differs from the absorbed-side derivative. The routine flags an exact boundary endpoint rather than assigning a two-sided derivative. The readout 1−S is probability of at least one hit in the pair. It does not count further hits after reset. A path with known endpoint crossings has hit with certainty.

A one-dimensional bridge has survival 1−exp(−2aᵢbᵢ). This holds after subtracting any affine boundary in log coordinates. If ρ=0, S equals the product of these two probabilities. For ρ>0 that product underestimates joint survival, and for ρ<0 it overestimates survival, allowing equality in degenerate limiting cases. To see this, sample the bridges on a finite interior grid and approximate the indicator of both positive paths by a product of smooth increasing functions of the individual sampled margins. Differentiate the Gaussian expectation with respect to ρ. Its cross-block derivatives multiply a pair of nonnegative slopes and the covariance increments min(s,t)−st≥0. All terms are nonnegative. Approximation followed by grid refinement gives monotonicity of the continuous event. For positive endpoint margins, touching exactly without crossing has zero probability. This also gives an identifiability distinction. The joint packet can locally recover ρ where its derivative is nonzero. Neither single-cell conditional marginal alone varies with ρ when the endpoints are fixed. Marginal scores alone under those conditions do not identify the coupling.

## Analytic gradients and consistency

Differentiate the displayed series in r, s, θ, φ and α, including the whitening map. The derivative with respect to the order is given by

$$
\partial_\nu I_\nu(z)=
\sum_{j\ge0}\frac{(z/2)^{2j+\nu}}{j!\,\Gamma(j+\nu+1)}
[\log(z/2)-\psi(j+\nu+1)].
$$

The radial derivative uses (I_{ν−1}+I_{ν+1})/2. On compact interior sets with |ρ| bounded away from 1 the gamma denominators give locally uniform convergence of the differentiated series. For example, ∂ρ W(x)₁=(ρx₁−x₂)/(1−ρ²)^{3/2}, ∂ρα=1/√(1−ρ²), and ∂ρνₙ=−νₙ∂ρα/α. The code differentiates the entire expression including the prefactor and both angular arguments. Spectral differentiation is an ordinary Jacobian for a probability-valued output. Integer event samples require an estimator for the stochastic objective.

There is an independent formula for the correlation derivative at independence. Let k(t,x,z)=g_t(z−x)−g_t(z+x) be the killed half-line Gaussian kernel and p the unrestricted two-dimensional transition density at independence. For coordinate i put

$$
J_i(u)=\int_0^\infty k(u,a_i,v)\,\partial_v k(1-u,v,b_i)\,dv .
$$

The generator's ρ derivative is ∂₁∂₂. Duhamel's formula for the absorbing kernel, then differentiation of the unrestricted denominator, yields

$$
\left.\partial_\rho S\right|_{0}
= p^{-1}\int_0^1 J_1(u)J_2(u)\,du
-S_0(b_1-a_1)(b_2-a_2).
$$

Each J uses four half-line truncated Gaussian moments. The independent derivative oracle has no Bessel functions and no numerical correlation differences. It checks the changing wedge angle and changing eigenfunction orders.

For an intermediate time fraction u, the vector M of interval-wide normalized margins has mean (1−u)a+ub and covariance u(1−u)Σρ. Given M, the two adjacent *pairs of processes* are independent. The surviving mass is therefore

$$
S(a,b;\rho)=E\left[
 S(a/\sqrt{u},M/\sqrt{u};\rho)\,
 S(M/\sqrt{1-u},b/\sqrt{1-u};\rho)
\right].
$$

The expectation is over the full intermediate endpoint law, including negative values with zero survival. It is invalid to multiply marginal probabilities of two simultaneously driven neurons without conditioning. The split identity also specifies how a packet should be marginalized if a previously available sensor observation goes missing. For a sampled skeleton and contracts selected using only that skeleton, the product over time is valid conditional on the skeleton when independent Brownian bridges remain within the intervals. A reset or an adaptive boundary observing the unseen intra-interval path changes the law.

## Numerical results

All fixture values and derivatives appear in results.json. At a=(.45,.80), b=(.70,.55), the independent product is 0.273535. Joint survival is 0.215427, 0.325187 and 0.373207 at correlations −.5, .4 and .7. The corresponding ρ derivatives are 0.115273, 0.141818 and 0.185469. For the last example, treating the outputs as independent overstates the union-hit probability by almost ten percentage points.

| Independent calculation | Cases | Maximum absolute error |
|---|---:|---:|
| Signed Gaussian images for α=π/n, n=2,3,4,5 | 16 | 5.00e−16 |
| Duhamel correlation derivatives at independence | 4 | 6.94e−17 |
| Central finite differences of the five coordinates | 80 | 4.52e−10 |
| Conditioning on a midpoint at 37% of the interval | 4 | 5.72e−12 |

The split calculation integrates over the positive quadrant with 64×64 Gauss–Legendre nodes and truncates each upper tail nine marginal standard deviations beyond the largest midpoint mean. The omitted probability is bounded by two one-sided normal tails. The scalar reference compares 48/80 angular and radial terms and restricts the product of the whitened radii to [1e−10,15]. Refinement verifies truncation on these fixtures. Floating-point relative accuracy near perfect absorption, extreme correlations and rare-event tails requires separate testing.

## Edits identified by joint observations

One scalar root solve recovers the joint response 0.21542711162238593 supplied by an independent six-image formula. The fitted ρ is −0.5000000000000026, with slope 0.115273. Thus a small probability error is locally magnified by about 8.68 in the inferred correlation. For sampled labels, 4,096 train endpoints and 8,192 new endpoints per seed used the same independent image teacher (true ρ=−.5), with Bernoulli joint-survival observations. Matching the average training response to the label mean gives the following results.

| Seed | Estimated ρ | Independent held Brier | Edited held Brier | Probability MAE versus teacher |
|---:|---:|---:|---:|---:|
| 9373 | −.4857 | .13762 | .13491 | .00139 |
| 5881 | −.4982 | .14364 | .14169 | .00017 |
| 20119 | −.3853 | .13900 | .13666 | .01117 |

This edits one identifiable shared correlation with fixed features, volatilities, boundaries and endpoint law. The synthetic teacher is in the model family. No representation learning, transformer comparison, speed comparison, or real-event advantage can be inferred from these three fits.

## Measured watch data

On UEA BasicMotions we re-used the official recordings and the earlier HCSN history-dependent walls. Within each 16-sample window observe the history through offset 11 and the final point at 15. Predict whether either of the two channels reaches its wall at the withheld offset 13. We kept every window with both observed endpoints strictly above both walls. Of 240 train and 240 test candidates, 180 and 202 windows met that condition. The train and test event counts were 21 and 18. All 40 test recordings contributed. Test recordings had previously appeared in the repository on another task. The midpoint task measures interpolation on a known sampling clock. Latent intrastep hits in the watch are unobserved.

The exact conditional event on the midpoint clock is 1−Φ₂(a₁+b₁,a₂+b₂;ρ), where Φ₂ is the standard bivariate normal distribution function. Conditional Brownian survival is evaluated spectrally for 201 of the 202 test windows. For one large-radius product we substitute the center of the rigorous Fréchet interval, of width 6.63e−14. Train prevalence and a logistic model with the same endpoints and correlation are additional controls. All decisions and data hashes are in WATCH_PROTOCOL.md and watch.json.

| Held method | Mean forecast | Brier | NLL |
|---|---:|---:|---:|
| Continuous union crossing | .49294 | .28444 | .81033 |
| Correlated, midpoint observation | .10164 | .08397 | .34333 |
| Independent, midpoint observation | .10287 | .08407 | .34397 |
| Training prevalence | .11667 | .08193 | .30444 |
| Trained logistic endpoint model | .11584 | .09394 | .35620 |

The observed frequency was .08911. Scoring a continuous event against a single sampled time overstates the target. The Brier difference for correlated midpoint minus continuous readout was −.20047 with 95% recording-resampling interval [−.23733,−.15711]. The correlated-minus-independent midpoint difference was −.000096 [−.000322,+.000145]. The train prevalence achieved the lowest held Brier and NLL. Only 13 held recordings contained a positive event and recordings share four people. The experiment therefore provides an observation-clock diagnostic and does not establish predictive value for the shared-noise parameter. Midpoint observation data cannot distinguish paths that cross and recover between samples.

## Replay

Use Python 3 with NumPy and SciPy. Run the following from this directory. The two TS files are distributed by the UEA archive.

```bash
python verify.py > replay.json
python calibrate.py > calibration-replay.json
python watch.py /path/to/BasicMotions_TRAIN.ts /path/to/BasicMotions_TEST.ts > watch-replay.json
```

## Sources

- Zhiguo He and Wei Xiong (2012), *Rollover Risk and Credit Risk*, equations 5–12 and Appendix A. [Published article](https://doi.org/10.1111/j.1540-6261.2012.01721.x)
- Bañuelos and Smits (1997), *Brownian motion in cones*, Lemma 1. [Published article](https://doi.org/10.1007/s004400050111)
- Atkinson and Singham (2015), *Multidimensional hitting time results for Brownian bridges with moving hyperplanar boundaries*, Result 2.1. [Author PDF](https://faculty.nps.edu/mpatkins/docs/3_brownianBridgeStatProb.pdf)
- Clements and UEA, *BasicMotions*. [Original dataset description](https://www.timeseriesclassification.com/description.php?Dataset=BasicMotions)

The [rare-hit and singular-correlation results](STABILITY.md) give a second image-and-integral representation, an interval accuracy check, corner limits and independently tested log-probability sensitivities for this two-cell model.
