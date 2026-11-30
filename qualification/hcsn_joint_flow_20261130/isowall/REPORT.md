# A genuine liability-composition coordinate at constant wall

Within the original stationary He–Xiong contract, fix interest rate, payout, diffusion, transaction liquidity premium, tax, recovery fraction and common debt maturity m. Keep the original stationary roll/refinance rule and recovery proportional to asset value at the barrier. Let C be the total **annual coupon** (currency/time) and P total principal (currency). With x=log(V/B)>0, the exact endogenous barrier B=a C+b P and equity E(x;C,P) are linear in the two liability inputs at fixed relative margin. The numerator of the paper's barrier formula is linear, its denominator is independent of C,P, and the linear continuation equation has a fixed log-domain after recentering at B. This statement need not carry over to a different rollover calendar, nonlinear recovery, or changing maturity.

The supplementary **perpetual American put** has its strike chosen to share the equity stopping wall, K=B(1+1/γ); in the continuation region Q=B exp(−γx)/γ. It is a designed neural port. In the original paper F is a first-passage probability, G the discounted first-passage quantity, and the risky bond has its own value and recovery. Q in the following theorem always denotes the supplementary put.

## Why equity can carry information that the boundary and put cannot see

Assume b≠0 and take ρ=−a/b. Increasing total annual coupon by y while changing principal by ρy holds the barrier fixed exactly. ρ has the units of time. Fix a reference contract (C₀,P₀), its boundary B₀ and price E₀(x). Define ψ(x) as the change in equity per unit change in annual coupon along this constant-barrier direction.

$$
\psi(x)=\frac{E(x;C_0+\Delta C,P_0+\rho\Delta C)-E_0(x)}{\Delta C}.
$$

Its units are currency divided by annual currency, hence time. Linearity makes this definition independent of nonzero admissible ΔC. Every contract can now be parametrized by s=B/B₀ and an annual-coupon displacement y. Exactly,

$$
C=s C_0+y,\qquad P=s P_0+\rho y,\qquad E=s E_0(x)+y\psi(x).
$$

At the published baseline a=−0.50977230 (time), b=1.14622180 (dimensionless), ρ=0.44474141 (time). At x=.56 all three freshly repriced contracts below have the same barrier B=67.44151539, supplementary put Q=6.74650091, and one-maturity first-passage probability F=.01035778 under the same original diffusion.

| Annual coupon | Principal | Equity |
|---:|---:|---:|
| 3.39 | 60.34578 | 55.08958 |
| 6.39 | 61.68000 | 59.71500 |
| 9.39 | 63.01422 | 64.34041 |

This supplies an independent intra-neuron channel even for a single atom. Equal current first-passage probability assumes identical drift, diffusion and margin. A neural architecture that feeds the changed equity back into subsequent drift can subsequently produce different hitting laws. The constant-wall family also makes precise what information a layer loses if it transmits the wall alone.

## Strict positivity and an explicit inverse

For ρ≥0 the composition response ψ(x) is strictly positive at every x>0. Write q=r+liquidity premium, π for the coupon tax shield fraction, τ for first passage and m for maturity. The forcing in the constant-barrier equity sensitivity equation is

$$
g(x)=g_\infty-\frac{G(x)-e^{-qm}F(x)}{mq}
          -\frac{e^{-qm}\rho}{m}F(x),\qquad
g_\infty=-(1-\pi)+\frac{(1/q-\rho)(1-e^{-qm})}{m}.
$$

For a common Brownian path, time to hit a more distant level increases. Both F and G−exp(−qm)F = E[(exp(−qτ)−exp(−qm))₊] decrease with x. Thus g increases strictly and starts at −(1−π)−ρ/m<0 under the baseline and any otherwise admissible nondegenerate parameters with that last coefficient positive. Write D=σ²/2 and η,−γ for the positive and negative roots of D z²+μz−r=0. Both contributing equities match and paste at the same boundary. Consequently ψ(0)=ψ′(0)=0 and solving the factored ODE gives

$$
\psi'(x)+\gamma\psi(x)=\frac{e^{\eta x}}{D}\int_x^\infty e^{-\eta z}g(z)\,dz,
\qquad \int_0^\infty e^{-\eta z}g(z)\,dz=0 .
$$

For x>0, the remaining tail is positive: if g(x)≤0 the removed initial integral is negative, and if g(x)>0 the tail integrates strictly positive values. Integrating the first-order equation proves ψ(x)>0. The derivative itself is positive as well. Differentiating the constant-coefficient equation gives the killed resolvent with source g′≥0, boundary ψ′(0)=0 and bounded terminal behavior. Its positive interior Green kernel yields ψ′>0. The asymptotic response is g∞/r. For the baseline this is 2.35052247.

A valid continuation target (B,Q,E) with B>0 and 0<Q<B/γ has the inverse

$$
x=-\gamma^{-1}\log(\gamma Q/B),\quad s=B/B_0,\quad
y=(E-sE_0(x))/\psi(x),\quad C=sC_0+y,\quad P=sP_0+\rho y.
$$

The target must also yield physically admissible C≥0 and P>0. If V is a fixed external input rather than a variable to be estimated or edited, x must equal log(V/B): only two input coordinates remain free. The formula solves three freely specified outputs only if the reserve V=B exp(x) is also a free coordinate. In (x,s,y) coordinates the absolute Jacobian determinant is B₀B exp(−γx)ψ(x), nonzero throughout the eligible continuation domain. At/after stopping, E=0 and the liability composition is unidentified. For ρ<0 the monotonic-forcing argument no longer applies automatically; direct local inversion still works at points with ψ≠0.

The local curvatures at contact give an exact conditioning warning. Because Dψ″(0)=−g(0), the ratio ψ(x)/x² tends to [(1−π)+ρ/m]/σ² (22.20683198 in the baseline). With B,Q held exact, an equity perturbation δE changes the recovered coupon by δE/ψ(x). A one-cent error corresponds to 4.6397 coupon units at x=.01 but .006486 at x=.56. The independent small-margin quadrature obtained a ratio of 22.20616796 at x=1e-5. At large x the exponentially small Q also amplifies absolute measurement error in the recovered margin.

## Independent repricing and finite precision

The 81 nonnominal structural settings vary volatility, maturity, recovery and premium. Seventy-two satisfy the global sufficient sign condition. The remaining nine also had positive sensitivities on the tested numerical grid, without the global guarantee. Across 1,215 newly constructed contracts, comparing the formula to independently initialized original price objects gave maximum absolute error 1.14e-13 in B, 1.27e-12 in E, and 2.22e-16 in recovered x. Maximum absolute recovery errors were 1.67e-10 for coupon and 4.96e-11 for principal. The constitutive price counterfactual and inverse can therefore be evaluated or edited directly under their stated observations.

For 1,024 independent baseline contracts we rounded each of the three ports on fixed uniform ranges: B in [55,80], Q in [0,80/γ], and E in [0,420]. Starting margins were log-uniform in [.006,1.5]. Every rounded (B,Q) still admitted a positive margin here. Rounded E pushed many recovered liabilities outside the economic domain; the procedure reports these explicitly.

| Bits per observed port | Median absolute coupon error overall | Median at x<.03 | Median at x≥.3 | Economically invalid recoveries |
|---:|---:|---:|---:|---:|
| 8 | 3.4720 | 20.9136 | .3955 | 401/1,024 |
| 12 | .1773 | 9.2427 | .02548 | 130/1,024 |
| 16 | .01091 | .3356 | .00167 | 0/1,024 |

These results give a model-specific mechanism for exact local editing and a precise requirement for transmitting usable financing-composition information. They do not identify desired hidden financial-style ports from ordinary class labels, and they do not establish multimodal accuracy.

Run `python verify.py` or regenerate with `python experiment.py DUAL_SPEECH_DIR ORIGINAL_PRICING_PY COMMON_WALL_PUT_PY --out results`. The original model is Zhiguo He and Wei Xiong, “Rollover Risk and Credit Risk,” *Journal of Finance* 67 (2012), 391–430, DOI 10.1111/j.1540-6261.2012.01721.x. Author PDF: https://www.princeton.edu/~wxiong/papers/rollover.pdf .
