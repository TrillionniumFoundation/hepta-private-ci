# A continuously moving endogenous barrier for indexed rollover debt

The stationary reference evaluates a contract at each incoming frame. A different case admits an exact future-aware solution for a continuously moving wall. Specify an observable, positive common index A. In an indexed contract, all face, coupon and rolling quantities payable in currency at a date are the fixed base coefficients times the index at that date. Default still pays the contractual fraction of the actual asset. This explicitly changes the contract of He and Xiong (2012); unindexed corporate debt has no such multiplier.

## Two-state pricing and stopping

Under the reference pricing measure assume dV/V=(r−δ)dt+σdW and dA/A=g dt+ν dB with instantaneous correlation ρ. Use constant coefficients with r>g, δ>0 and s²=σ²+ν²−2ρσν>0. The debt liquidity spread ξk stays constant. Let Y=V/A. Switch to the index-weighted probability law on each finite horizon, with density Aₜ exp(−gt)/A₀. The density is a true exponential martingale for constant ν. Under the new law, Y has geometric drift r−g−δ and volatility s. A time-t payoff Aₜh(Yₜ), discounted originally at r or q=r+ξk, becomes A₀ times a payoff h(Yₜ) discounted at r−g or q−g. The transformation holds for bounded stopping times. Apply discounted integrability and localization to the perpetual equity stopping problem. The original asset term is controlled by E[e^(−rt)Vₜ]=V₀e^(−δt); the indexed constants by A₀e^(−(r−g)t).

Price the stationary problem with r*=r−g, σ*=s, original δ, original liquidity spread, and unindexed principal/coupon in base units. Write b*, E*, d* for its boundary, equity and debt price. The two-dimensional values at any (v,a), a>0, are

    B(a)=a b*,      E(v,a)=a E*(v/a),      d(v,a,m)=a d*(v/a,m).

The actual recovery at a stopping time is αA_τ b*/m. The difference between the indexed default-free-with-the-same-spread quote and the risky quote scales by a as well. The ample stationary recovery conditions in the neighboring obstacle reports carry over pointwise to the whole moving stopping region v≤ab*. The moving wall follows the actual continuous path of A. The financial prices account for the law of future index changes. Pointwise revaluation of only the nominal principal at its present value generally gives a different wall.

For a second proof, apply the original two-state generator to a f(v/a). Dividing by a reduces the discounted differential operator to

    (s²/2)y² f″(y)+(r−g−δ)y f′(y)−(r−g)f(y).

On the wall, E*=E*′=0 also gives E_v=E_a=0. These contact derivatives are regular across both coordinates. Default probability and instantaneous first-passage flux retain their own boundary conditions.

## Neural interpretation and testable restrictions

On a fixed indexed law, a layer can send log B=log A+log b* or a dimensionless margin log(V/B). The latter cancels a common multiplicative rescaling of V and A. When the contract parameters are fixed, the boundary wire represents the index exactly up to an additive constant. Thus its usefulness as a communication channel cannot, by itself, establish any representational advantage for the price feedback. Layer-specific trainable g, ν, ρ, σ can enter the conditional price law on its regular parameter domain. The actual event probability follows the physical input dynamics; using the index-weighted probability for pricing does not by itself calibrate physiological firing. Genuine repeated spiking still uses depletion and a declared reset/refractory law.

Coefficients depending only on time and the ratio Y can preserve a one-dimensional, variable-coefficient stopping problem while losing the constant-coefficient closed form. A control depending on nominal A itself, on an independent latent state or on its history can require additional state. If g varies stochastically, a change of measure needs the true martingale A exp(−∫g ds)/A₀. The reduction above proves a moving-boundary model for the stated constant-coefficient index process. For a general future control law, one must value its induced joint continuation problem. Layerwise application of a frozen stationary formula has a narrower interpretation.

## Independent numerical verification

check_index.py reads the pinned #7284 pricing.py, obtains the normalized closed form, then evaluates the bond under the original joint measure by distinct integrals. For outstanding log-distance x, write the original log-ratio drift μ=r−δ−σ²/2−g+ν²/2, c=(ρσν−ν²)/s². At terminal log-distance z the conditional index multiplier is exp(gt+c(z−x−μt)−c²s²t/2); survival conditional on the endpoint has probability 1−exp(−2xz/(s²t)) for z>0. At first hit use z=0 with the inverse-Gaussian hitting-time density. A separate two-state finite-difference stencil evaluates the equity ODE in log(v) and log(a) using the quadrature bond for the running income.

Six contracts, three positive log-margins and two current index values give 18 bond comparisons and 36 equity-equation checks. Maximum absolute discrepancies are 4.84e−11 bond-price units and 1.93e−5 two-state PDE residual units. The independent density quadrature truncates standardized Gaussian tails at 12 standard deviations. Exponential tilting shifts the standard normal by c s √t, of magnitude at most ν√t; for this panel the omitted index-weighted mass per integral is bounded by 2 exp(.015) Φ(−11.82) < 3.14e−32. For g=.015, ν=.12 and ρ equal to −.65, 0 and .65, normalized walls are 66.93524635, 68.82002191 and 69.82827952. All have current A=1 and identical instantaneous nominal principal; the stationary unindexed reference would quote 67.44151539. The deterministic-growth case g=.015, ν=0 gives 69.45827411. These figures test the effect of future covariation and growth separately from spot face value.

## Prior project evidence

The project’s November 29 evidence package had already derived the tradable-index reduction, including common return shocks whose directions may depend on past firing when the relative variance stays constant. Take S=A, index yield δ_S=r−g, asset yield δ_V=δ, and squared relative volatility σ²+ν²−2ρσν to recover the constant-coefficient case above. It also implemented the supplementary same-wall perpetual American put. The contribution of this directory is the independent repricing under the original joint measure, the six growth/covariance controls, and the interaction with the verified stationary obstacle conditions. See the previous [full report](https://chatgpt.com/library?file_id=libfile_fde3_f-f9b672bf66108191ba9508ee45f82851_0ce1b0b60ad08191b6976e2fe4851ad1&account_id=personal) and its [evidence package](https://chatgpt.com/library?file_id=libfile_fde3_f-b571d12856088191ad48a792fcd4bb88_0ce1b0b60ad08191b6976e2fe4851ad1&account_id=personal), especially theory/indexed/README.zh.md and literal/operators.py.
