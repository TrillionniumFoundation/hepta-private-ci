# A compact obstacle test and a larger verified He–Xiong training region

## Exact necessary and sufficient criterion

Use the stationary contract, including δ>0, from the [global obstacle derivation](../hcsn_hx_global_obstacle/REPORT.md). Take its unique positive smooth-fit candidate b. Let D=σ²/2, log-margin x=log(V/b), λ<0<η denote the two characteristic roots, H=(1−π)C+p, and f_b(x)=δb exp(x)+d(x)−H. For V≤b the bounded debt quote may be constant R=αb/m or proportional αV/m, as in [#7284](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7284). More generally d(V)≤R and d(b)=R suffice.

Put L=max(0,log(H/(δb))) and for x∈[0,L] compute

    K(x) = ∫₀ˣ exp(−ηs)[1−exp(−(η−λ)(x−s))] f_b(s) ds.

The candidate hitting time maximizes discounted cumulative equity cash flow at the self-consistent fixed quote if and only if f_b(0)≤0 and K(x)≤0 for all x∈[0,L]. To conclude continuation is strictly preferable above b, require strict negativity for 0<x≤L. The C¹, zero-on-stopping-region equity remains the same object used by the verification argument. This criterion concerns a given stationary threshold and associated debt-pricing convention.

**Proof.** Variation of constants under E(0)=E′(0)=0 gives E(x)=−exp(ηx)K(x)/[D(η−λ)]. The root ensures weighted cancellation at infinity. Since debt is nonnegative, f_b(x)≥0 for x≥L and f_b(x)>0 for x>L. There the tail integral J(x)=∫ₓ^∞ exp(−ηs) f_b(s)ds>0, and E′−λE=exp(ηx)J(x)/D>0. Nonnegative E(L) implies strictly positive E(x) for all x>L. On the stopping side δV+d(V)−H≤f_b(0)≤0. The variational inequality and transversality follow as in the linked derivation. Conversely, immediate stopping pays zero, so negative continuation anywhere contradicts optimality. And f_b(0)>0 implies E″(0+)=−f_b(0)/D<0 and negative continuation near contact. This proves both directions and reduces even a nonmonotone cash-flow problem to a bounded one-dimensional interval. Evaluating K at isolated sample points only gives a necessary check on those points.

## An analytic one-crossing rule beyond monotone debt

A score based on a verified one-crossing property avoids direct numerical sign testing close to K(0)=0. The bond's discounted payoff if it defaults at u≤m is c/q+(R−c/q)exp(−qu). If it survives to maturity, replace R by p and u by m. Hence in every state

    d(x) ≤ M = max{R, c/q+[max(p,R)−c/q]exp(−qm)}.

If H−M>δb, define X=log((H−M)/(δb))>0. Then f_b(x)<0 for 0≤x<X and f_b(X)≤0, regardless of monotonicity of the bond value. For x≥X it suffices to show f′_b(x)>0. Combined with f_b→∞ this implies the single crossing and strict global equity positivity.

Define μ₊=max(μ,0), K₀(t)=√(2/π)/(σ√t)+2μ₊/σ², and Q_X(t)=exp(−(X−|μ|t)₊²/(2σ²t)). For x≥X the reflection formula for the survival probability S(x,t) gives

    0 ≤ ∂ₓS(x,t) ≤ K₀(t) Q_X(t).

To verify the upper bound, write the exact derivative as 2φ((x+μt)/(σ√t))/(σ√t)+(2μ/σ²)exp(−2μx/σ²)Φ((−x+μt)/(σ√t)). For μ≤0 the second term is nonpositive. The Gaussian in the first is at most exp(−(X−|μ|t)₊²/(2σ²t))/√(2π). For μ>0, if X≤μt use Φ≤1 and exp(−2μx/σ²)≤1 for the second term. If X>μt, the Gaussian upper-tail bound Φ(−a)≤exp(−a²/2) for a≥0, multiplied by the exponential prefactor, gives exp(−(x+μt)²/(2σ²t)). Nonnegativity follows by coupling starting states on the same Brownian path. Q_X(t) is nondecreasing: (X/√t−|μ|√t)₊ is nonincreasing.

Choose any deterministic partition of [0,m]. A rigorous upper bound for ∂ₓU uniformly on x≥X is

    K_U = Σ_[l,u] exp(−ql) Q_X(u)
                 [2√(2/π)(√u−√l)/σ + (2μ₊/σ²)(u−l)].

For ∂ₓT, take K_T=exp(−qm)K₀(m)Q_X(m). Since d=R+(c−qR)U+(p−R)T, the uniform cash-flow slope obeys

    f′_b(x) ≥ H−M − (qR−c)₊ K_U − (R−p)₊ K_T.

A positive right-hand side gives a second analytic sufficient domain, applicable even if equity cash flow decreases near contact. Negative boundary flow by itself is weaker than this test. An inconclusive bound leads back to the necessary and sufficient compact criterion.

## Directed interval results

Run `python qualification/hcsn_hx_obstacle_interval/classify.py`. The script encloses the published equation (12), the sign decisions, and the derivative lower bounds using interval arithmetic (`mpmath.iv`, 50 decimal digits). Decimal inputs are parsed as interval enclosures. The normal CDF uses the integral of a 64-term exponential Taylor expansion with an explicit signed-error enclosure of radius |x|(|x|²/2)⁶⁴/[64!·129·√(2π)]. At zero liquidity premium the coalescent term uses the derivative limit. Sixteen time partitions suffice throughout this panel. JSON limits are widened to adjacent binary64 values for inspection after the interval comparisons. The mathematical proof is independent of precision. The numerical classification relies on the interval library's elementary operations.

| Decision on 108 exact decimal contracts | Number | Worst strict margin where applicable |
|---|---:|---:|
| Monotone bond cash-flow coefficients | 72 | — |
| Global one-crossing by the tail derivative bound | 14 | f′≥2.64596055 on x≥X |
| Positive boundary flow implies genuinely negative equity | 22 | f_b(0)≥0.43692944 |
| Unresolved on this panel | 0 | — |

Thus 86 contracts are admissible for every asset level under the stated stationary convention. The 22 rejections follow from a neighborhood of the exact contact. The result classifies this entire factorial panel and supplies a compact analytic criterion for other cases. Feasibility at arbitrarily chosen parameters, trainable moving boundaries and coupled regeneration remain separate questions. Full parameters and enclosures for each of the 108 cases are in `result.json`. The finite grid of asset values in the earlier report played no role in these interval decisions.

## The input family actually used in the standalone encoder

At [#7284, fixed revision 896a243](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/896a2432ce7170cdd6ee2c39be4b830d3f83ae61/qualification/hcsn-reference), the default contract takes r=.08, δ=.02, σ=.23, π=.27, α=.60, C=6.39, m=1 and liquidity premium .01. These are the standalone encoder's defaults. The older financial-oracle panel uses r=.05, P=60, C=4 and π=.25, with different nominal boundary 64.6251766753. The input and previous-state feedback in the standalone encoder modulate P within 61.68×[.72,1.28]. At fixed other parameters N is affine in P, and the boundary denominator is constant. Both p−αb/m and c/q−αb/m are therefore affine in P. Endpoint positivity proves the financial obstacle for every asset and every principal in the full continuous input interval.

| P multiplier | b | p−R | c/q−R |
|---|---:|---:|---:|
| .72 | 47.64580648 | 15.82211611 | 42.41251611 |
| 1.28 | 87.23722430 | 26.60806542 | 18.65766542 |

The same directed-interval script encloses the two endpoint contracts and checks both inequalities strictly. This result applies to the exact real-arithmetic stationary quote used at each presented principal. It does not assert that a dynamically changing principal is a stationary contract across future time, nor that the finite-precision transport or downstream task loss equals this value. The stopped-side proportional-recovery convention used in that source obeys d(V)≤R throughout V≤b.
