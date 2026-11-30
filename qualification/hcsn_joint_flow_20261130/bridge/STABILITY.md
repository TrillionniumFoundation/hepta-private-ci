# Rare hits, common noise, and numerical resolution

The first reference uses a Bessel series for joint survival S. In rare-event regimes computing 1−S in binary64 can erase the event. We derived and tested a second representation for log Q, where Q is the probability that either of the two cells hits its prescribed wall between observed endpoints. It uses Gaussian images and a one-dimensional integral. The implementation covers two cells, finite positive endpoint margins and a nonsingular constant covariance inside each interval.

## An independent value formula

Use the whitened wedge notation from REPORT.md. Set h=π/α, D=θ−φ, U=θ+φ, z=rs. For any β, define the *finite* set of images γ=β+2kα with |γ|≤π. Assign half weight to the endpoints |γ|=π. Write A(β) for their sum of exp[z(cos γ−cos D)]. Define

$$
g(v,t)=\frac{\sin v}{\cosh(ht)-\cos v},\qquad
G(\beta,t)=g(h(\pi+\beta),t)+g(h(\pi-\beta),t).
$$

Away from an image exactly at cutoff the first-hit formula is

$$
Q = A(U) - [A(D)-1] +
\frac{h}{2\pi}\int_0^\infty e^{-z(\cosh t+\cos D)}
\{G(D,t)-G(U,t)\}\,dt .
$$

At cutoff take the symmetric limit with half weight and the corresponding angular term zero. In code the identity image is omitted before summing. To derive the formula, apply the Schläfli integral to each order nh in H(β)=I₀(z)+2Σ Iₙₕ(z) cos(nhβ). The product-to-sum identity gives S=h exp(−z cos D)[H(D)−H(U)]. The cosine series on [0,π] is the periodized delta measure with spacing 2π/h; equivalently insert a factor cⁿ, 0<c<1, and take its Poisson-kernel limit. This yields the finite image sum. The second Schläfli integral uses Σ e^{−nht}sin(nv)=sin(v)/[2(cosh(ht)−cos v)]. Near an image cutoff the angular kernel concentrates at zero. The change of variable w=exp(−ht) produces a Cauchy density in w. Integrating in its arctangent coordinate removes the peak from the quadrature. [NIST DLMF, equation 10.32.4](https://dlmf.nist.gov/10.32.E4)

The one-dimensional marginals qᵢ=exp(−2aᵢbᵢ) satisfy max(qᵢ)≤Q≤q₁+q₂. We therefore compute log Q by scaling each term to the larger single-hit probability. This keeps the final normalized quantity between one and two even when the unscaled probability underflows. The integral of |g(v,t)| over the positive half-line is at most π/h. Consequently the absolute omitted correction is at most

$$
2\exp[-2z\cos^2(D/2)].
$$

The float implementation can skip quadrature when this bound is small relative to max(qᵢ). The routine reports a numerical error estimate, which includes quadrature and floating-point summation terms. Angular rounding and library errors are not covered by that estimate.

## A decidable accuracy test

`log_hit_enclosure` runs a separate outward-rounded interval calculation. It encloses each image weight at 45 decimal digits, includes the full bound on the omitted correction, and intersects that interval with the marginal Fréchet bounds and the correlation sign bound from REPORT.md. An image whose cutoff membership is ambiguous receives a weight interval between zero and one. The reported binary64 log bounds are rounded outward by a further representable step. This routine is serial because its interval precision is process-global. Its input convention is the supplied binary64 numbers.

A call returns `resolved=true` if the width of its log-probability interval is at most the requested width, default 1e−9. The interval can be wide where diffraction matters. In those cases the quadrature value can still agree with an independent solution, but the interval test has not established the requested precision. Interior states are required and an explicit image-count limit h≤4096 bounds the work. Rare-hit accuracy and rare-*survival* accuracy are different numerical targets. The log-hit enclosure gives limited resolution of a very small 1−Q.

`sensitivity` returns finite-difference derivatives of log Q with respect to the four log margins and the Fisher coordinate atanh ρ. The transformed log-margin derivative multiplies the corresponding raw-margin derivative by that margin; the Fisher derivative multiplies the raw-ρ derivative by 1−ρ². Centered five-point differences, step refinement, and local value-error estimates flag unresolved directions. This derivative flag is numerical. It does not provide a rigorous interval for a derivative. The analytic interior gradient continues to be independently available via bridge.py in its stated range. In particular, a derivative reported as unresolved must not be interpreted as a known zero.

## What happens at singular correlation

Couple the second innovation as ρW₁+√(1−ρ²)W⊥. This tends uniformly in probability to W₁ or −W₁ on a finite interval. With fixed positive endpoint margins and continuous piecewise-affine walls, the event probabilities converge to the corresponding one-dimensional limits by continuity, since tangency without crossing has probability zero.

- At ρ=1 a single standard bridge is compared with the lower envelope of two affine margins. If their order changes, integrate over the common margin at the unique switch time and multiply the appropriate one-dimensional bridge survivals on either side. If their order is fixed, the smaller margin defines the single barrier throughout.
- At ρ=−1 and equal constant margins d in both cells, survival equals the probability that the scalar bridge stays between −d and d. Its complementary probability is 2Σₖ≥₁(−1)ᵏ⁻¹exp(−2k²d²).

At identical left margins x and identical right margins y, whitening gives θ=φ=α/2 and z=2xy/(1+ρ). The conditional survival simplifies to 4h exp(−z) Σ_{n odd} Iₙₕ(z). Taylor expansion in h around one is valid by absolute convergence of the order derivatives. Since h=1+√[2(1−ρ)]/π+O(1−ρ), as ρ approaches one,

$$
Q(\rho)=e^{-2xy} + C(xy)\sqrt{1-\rho}+O(1-\rho),
$$

$$
C(z)=-\frac{4\sqrt{2}}{\pi}e^{-z}
\sum_{n\;\mathrm{odd}}[I_n(z)+n\,\partial_\nu I_\nu(z)|_{\nu=n}].
$$

For x=y=.8 the independently computed coefficient is .22108524. At ρ=1−10⁻⁸ the observed coefficient is .22108228. Here the raw-ρ slope diverges in magnitude as the covariance becomes singular while the Fisher-coordinate slope tends to zero. Ordinary differentiability at interior ρ does not extend uniformly to ρ=1.

## Measured accuracy

| Check | Result |
|---|---:|
| 15 overlap fixtures versus analytic Bessel values | maximum hit probability difference 3.33e−16 |
| 75 log-margin and Fisher slopes versus transformed analytic derivatives | maximum difference 8.83e−13 |
| 4 rare-hit cases versus the independent scalar formula or 105-decimal Bessel representation | maximum absolute log difference 1.14e−13 |
| a=b=(20,20), ρ=0 | log Q=−799.3068528194401, binary64 exp(log Q) underflows |
| a=b=(.8,.8), ρ=−.999999 | z≈1.28 million, Q=.5441423813, absolute distance to antithetic limit 3.03e−8 |
| a=b=(.8,.8), ρ=.99999999 | Q=.2780594087, absolute distance to common limit 2.21e−5 |
| a=(.45,.80), b=(.70,.55), ρ=.99999999 | z≈2.625 million, Q=.5494681139, absolute distance to common limit 4.47e−9 |

The comparison to a singular limit measures convergence of different laws. It is not a numerical error bound at the nearby nonsingular correlation. All 15 overlap tests use nonsingular covariances with both independently evaluated formulas.

At a=(5,4.7), b=(5.1,4.9), ρ=.57, the derivative of log Q with respect to atanh ρ was −6.8730e−7. It differed from a high-precision spectral difference by 1.44e−12. At a=b=(8,8), ρ=.65, log Q was −127.30685281944 and had a narrow value enclosure. The Fisher-coordinate slope was unresolved; its independent magnitude was approximately 5.84e−12. Strong value accuracy thus does not imply a useful correlation training signal. In the extreme independent a=b=(20,20) case the maximum absolute discrepancy across four log-margin slopes was 2.61e−7 on slopes of magnitude 400.

Inputs with exactly singular correlation or on a wall were rejected by the tail-gradient interface. Inputs with ρ=−.9999999999 and ρ=−.999999999 exceeded the image budget. The raw failures, numerical intervals and per-direction resolution flags remain in stress.json. The measured domain concerns a conditional two-cell mathematical model. Timing, predictive task quality, deep-network gradient propagation and correlations between larger groups require their own evidence.

Replay with Python, NumPy, SciPy and mpmath using `python stress.py > stress-replay.json`.

## Tightening the value enclosure by independent positive series

`spectral_bounds.py` intersects the image enclosure with an outward-rounded eigenfunction enclosure for z≤40. It sums the positive defining series for each Bessel function in 75-decimal interval arithmetic. After the radial term ratio falls below one, the omitted radial terms are bounded by the next term times the corresponding geometric multiplier. The angular factors can have either sign and are handled by interval multiplication. An envelope for one mode is

$$
I_\nu(z) \le B_\nu(z)
=\frac{(z/2)^\nu}{\Gamma(\nu+1)}\exp\left(\frac{z^2}{4(\nu+1)}\right).
$$

For order increment h=π/α≥1, the ratio of successive envelopes is at most [z/(2(ν+1))]ʰ. This follows from Γ(ν+1+h)/Γ(ν+1)≥(ν+1)ʰ by Jensen's inequality under the unit-scale Gamma(ν+1) distribution. Hence the omitted angular series has a computable geometric upper bound after that ratio becomes smaller than one. Multiplication by the heat-kernel prefactor translates it to an absolute probability error. The calculation encloses final log Q before binary64 rounding.

At width 1e−9 all four rare-hit fixtures are now resolved. For the correlated a=(5,4.7), b=(5.1,4.9) case the original image enclosure had width 2.55e−7; the intersected enclosure has width 7.47e−11. All four symmetric near-common-noise fixtures are resolved in nine angular modes each, with enclosure widths between 9.46e−12 and 4.89e−11. Five of eight near-positive-singular fixtures and all three near-negative-singular fixtures are resolved. In the three remaining fixtures the dominant cell changes between endpoints and z exceeds the interval-spectrum range; their image enclosure still has width .310435 in log Q. These are retained in spectral-bounds.json. Run `python spectral_bounds.py` after reproducing the stress results.

## Resolving the three changing-order cases

A third enclosure resolves the three remaining fixtures. It rigorously integrates the previously omitted angular correction with 55-decimal interval arithmetic. Scale time by x=√z t. On x≥L the combined omitted integral is bounded by 2 exp[−2z cos²(D/2)] exp(−L²/2). We used L=10. On [0,L] there are four signed terms. For each angular argument v, let d be its distance from 2π times an integer. A positive d separates the integration path from the nearest complex pole. Choose

$$
R=\min\left(\tfrac12,\frac{\sqrt z\,d}{2h},\tfrac\pi2\sqrt z\right).
$$

On a disk of radius R around any real point, the modulus of exp[−z(cosh(x/√z)−1)] is at most exp(R²/2). Factoring the angular denominator into two hyperbolic sines bounds its modulus below by 2 sin²(d/4). This yields a uniform complex bound M for the entire signed term, including its prefactor. By Cauchy's estimate, its sixteenth derivative divided by 16! is at most M/R¹⁶. An eight-node Gaussian quadrature panel of width l then has absolute error at most

$$
\frac{l}{17\binom{16}{8}^2}\left(\frac lR\right)^{16} M .
$$

All Gaussian nodes are isolated as rational brackets for distinct simple roots of the eighth Legendre polynomial. The weights, integrand, panel sum and error are enclosed using interval arithmetic. The reference emits a failure status when an angular cutoff is ambiguous, the pole is too close, or the requested truncation/panel bounds exceed the work budget.

For ρ=.9999, .999999 and .99999999, the four angular terms each used 45, 40, 52 and 127 panels respectively. The log-probability widths were 6.02e−13, 5.90e−13 and 5.90e−13. This closes the value-resolution test on all 15 pre-existing limit and rare-hit fixtures at width 1e−9. The three earlier wide intervals remain available for comparison. Coverage of these inputs does not imply that every two-cell input falls in a numerically resolved domain; exact cutoffs, out-of-budget states, and derivative flags remain explicit. Reproduce the final intersection with `python integral_bounds.py > integral-bounds-replay.json`. Source files `stress.json` and `spectral-bounds.json` must already be present.
