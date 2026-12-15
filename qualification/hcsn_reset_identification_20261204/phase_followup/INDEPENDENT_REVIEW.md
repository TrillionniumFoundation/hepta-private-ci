# Read-only review of the original-price deterministic bottleneck follow-up

Reviewer scope: read the frozen protocol, current study source, numerical results, report, preserved serialization failure and source seals in `qualification/hcsn_reset_identification_20261204/phase_followup`. No new trajectories, quadrature runs, training, parameter fitting or owner calls were performed. This is an analytic/source review, not a second numerical replication.

## Analytic conclusion

The stated conditional saddle-node formulas and signs are correct. Suppose the fixed force H has an interior minimum x_c with H(x_c)=I_c, H'(x_c)=0 and H''(x_c)=2κ>0, and H>I_c elsewhere on the compact wall-to-reset interval. For δ=I_c−I>0, every fixed reset strictly above x_c crosses a full bottleneck. In a neighborhood of x_c,

\[
H(x)-I=\delta+\kappa(x-x_c)^2+o((x-x_c)^2).
\]

Scaling y=(x−x_c)√(κ/δ), the two needed integrals have separate leading terms:

\[
\tau(I)\sim\frac1{\sqrt{\kappa\delta}}\int_{-\infty}^{\infty}\frac{dy}{1+y^2}
=\frac\pi{\sqrt{\kappa\delta}},
\]

\[
\tau'(I)=\int\frac{dx}{(H(x)-I)^2}
\sim\frac1{\sqrt\kappa\,\delta^{3/2}}\int_{-\infty}^{\infty}\frac{dy}{(1+y^2)^2}
=\frac\pi{2\sqrt\kappa\,\delta^{3/2}}.
\]

This independently derives the derivative asymptotic; it does not infer it merely by differentiating an unspecified asymptotic remainder. Positivity away from the unique minimum bounds the complementary integrals; the local quadratic bounds justify the scaled leading terms.

For fixed IID reset weights with no atom exactly at x_c, let w_+ be the total weight strictly above x_c. If w_+>0 and the hard refractory h is fixed, m=h+Σw_kτ_k satisfies

\[
m\sim\frac{\pi w_+}{\sqrt{\kappa\delta}},\qquad
\rho=1/m\sim\frac{\sqrt{\kappa\delta}}{\pi w_+},\qquad
\rho'(I)=-m'/m^2\sim-\frac{\sqrt\kappa}{2\pi w_+\sqrt\delta}.
\]

The negative derivative is consistent with the chosen margin convention: increasing I slows motion toward the wall. For I>I_c, the local left equilibrium is unstable and the right one stable because the linearization is −H'. This is the usual orientation of this saddle-node normal form; it is not a claim about the entire reset process above criticality.

The current supports .15, .4, .65 are fixed. The first two are strictly below the detected x_c≈.404069; their passage times remain finite in this conditional limit, although the .4 contribution is large before the asymptotic regime. The .65 support has weight .25, so w_+=.25. If a different design placed a reset exactly at x_c, its half-bottleneck contribution would enter with half its mass; if reset locations or weights depended on I, additional terms and regimes would require separate analysis.

## Scope and numerical evidence

The report correctly distinguishes numerical critical-point detection from a rigorous interval root count, and treats H>I_c on the full passage interval as an explicit hypothesis rather than something certified by the 513-point search. The finite-difference comparison checks the analytic H'' implementation; it does not prove the global hypothesis. These remain zero-diffusion, infinite-time renewal-rate conclusions for the newly defined neural force using original financial prices. They are not original financial-model reset theorems, statements about the actual noisy bridge, or proofs about a trained network loss.

The archived warning at δ=1e−8 is retained. The corresponding output cannot be promoted to a rigorous tolerance certificate. The report keeps every predeclared δ and does not change success thresholds after observing the asymptotic ratios.

The derivative formulas in `passage_derivatives` agree with differentiating exp(a x) Φ((c−x)/w) twice: the density term in the second derivative is −density·(2a/w+z/w²). The equity second derivative uses its pricing ODE, and the saturation first/second derivatives have the correct chain rule. No substantive algebraic error was found in this read-only review.

## Source and failure-retention checks

All entries in the current `SOURCE_SEAL.json` match their files. Direct diff of the preserved failed source and current source shows exactly one change: wrap the `second_derivative_check_pass` NumPy boolean in `bool(...)` for JSON serialization. Both saved figure files have SHA-256 `941ac1e257b2cc9bfc5e0b93ffa917d707a62d87b767939dd1a301a53cfe1fdb`. The source hashes are:

- Preserved failed source: `e75ed84d8ce60e1b100272f0ed8823ab303acf2a9759435a824fd5ba10bb5d79`.
- Current source: `7639b2827c5e120970568743fc98d485ccf1c6b6dfb71048c46c7e93cd4e552e`.
- Frozen protocol: `f2fc7ae5f07d74468c5720ca7cf52b8a6caa166f6aa0d943434895ba74b2297d`.

Recommended wording remains “numerically detected candidate nondegenerate critical point, with a conditional bottleneck asymptotic.” No additional numerical run is needed to support this narrower conclusion.
