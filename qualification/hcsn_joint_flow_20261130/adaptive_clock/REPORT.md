# Count uncertainty when the neural drive changes within a prediction window

The finite first-passage formula in analytic_counts is exact when future drift and diffusion are frozen. Neuronal feedback can change both before the next firing. A pathwise comparison gives a valid count interval even when those changes depend on earlier random outcomes. A useful test of the frozen approximation is how wide this interval becomes under admissible coefficient variation.

Let inward progress during active physical time s be the continuous semimartingale Y_s = integral b_u du + M_s, starting at zero. Write d<M>_s = q_s ds, with adapted coefficients, deterministic bounds 0<q_min ≤ q_s ≤ q_max, and beta_min ≤ b_s/q_s ≤ beta_max. After a crossing, subtract a known deterministic positive distance to reset the gap. Equivalently the unrolled progress process hits successive increasing thresholds D_n = d_1+...+d_n. This representation allows predictable feedback of the observed state, prior crossings and time into b and q. It assumes no overshoot jumps. During each deterministic refractory delay rho, progress is suspended. Switches during active time must keep the coefficient bounds. A separate initially refractory cohort with remaining delay h uses physical horizon T−h.

Set t_n = T−(n−1)rho for an initially active cell. If t_n≤0, the nth event has zero probability. Otherwise, by the continuous martingale time-change theorem, the unrolled process at variance time v is B_v + integral_0^v beta_w dw for a standard Brownian motion B. The transformed integrand remains within the same deterministic bounds. This applies up to the required finite horizon; coefficients can be extended within bounds if needed to define the Brownian clock beyond it. On each path B_v+beta_min v ≤ Y_{s(v)} ≤ B_v+beta_max v. The variance accumulated by active time t_n belongs to [q_min t_n,q_max t_n]. Applying pathwise suprema gives

$$
F(D_n,q_{min}t_n;\beta_{min})\;\le\;P(N(T)\ge n)\;\le\;F(D_n,q_{max}t_n;\beta_{max}),
$$

where F is the constant unit-variance first-hit probability with inward drift beta. The event in the middle uses exactly n−1 refractory waits before firing n. The inclusion uses monotonicity of an all-time maximum in its variance-time horizon, so a negative drift is also permitted. No independence between the random variance clock and its Brownian driver is assumed. If each reset distance is random but has known deterministic lower and upper bounds, apply the upper cumulative distance to the lower probability and the lower cumulative distance to the upper probability, provided a common continuous unrolled process with those ordered thresholds exists. Jumps of a common wall or immediate avalanches need a different representation. [Dubins and Schwarz (1965)](https://doi.org/10.1073/pnas.53.5.913)

## Stress test

The synthetic study uses four thresholds built from distances .17, .22, .25 and .28. At the eight clock decisions in the first arm, the finite-maturity equity and common-wall perpetual put at the current margin affect the next drift and variance. The source is the original SHA-verified repository implementation. Between decisions coefficients are constant. The joint Gaussian endpoint and Brownian-bridge maximum sample all interior crossings without a discrete endpoint approximation. In the second arm each firing has a .07 refractory delay and the previous realized waiting time changes both coefficients of the next flight; exact inverse-Gaussian waiting times simulate complete cycles. Four radii and two arms use 150,000 paths each. The radius restricts both the variance rate and drift per unit variance to [1−radius,1+radius] times their positive baseline values.

| Radius | Maximum probability-band width, price-feedback arm | Maximum error from substituting frozen coefficients, estimated | Intermediate probability-band result |
|---:|---:|---:|---|
| 0% | 0.000 | 0.00078 | Agreement to simulation variation |
| 5% | 0.133 | 0.0147 | All four empirical probabilities inside |
| 20% | 0.500 | 0.0605 | All four empirical probabilities inside |
| 40% | 0.826 | 0.1207 | All four empirical probabilities inside |

For example, at 20% the expected count through event four had proven bounds [2.038,3.385], with Monte Carlo value 2.862. In the refractory arm the interval was [1.855,3.078] with Monte Carlo value 2.467. All zero-radius comparisons were within 1.73 Monte Carlo standard errors. The nonzero-radius comparisons fell inside the deterministic bounds. The price-driven example shows why local differentiability alone cannot justify propagating a frozen future formula through large time-varying feedback. The bounds constrain probabilities and expected counts, not their parameter derivatives. A narrower enclosure for strongly variable coefficients would require finer dynamics or conditioning. This section is a mathematical comparison and synthetic test; the donor forecast in the adjacent directory supplies independent measurement of a different, frozen model.

Run python bounds.py against the pinned runtime/src/hepta_continuous_spiking directory. PROTOCOL.md lists the fixed scenarios and results.json contains all probability endpoints, frequencies and scaling bounds.
