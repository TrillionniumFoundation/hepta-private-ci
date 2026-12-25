# Fixed original-price drift diagnostic

Freeze this plan and the script before evaluating the diagnostic. Date: 2026-12-04, America/New_York. This is a deterministic explanation of the already frozen reset-bridge model, not another fitted model or benchmark.

Use the exact sibling `hx_reset_bridge` source and its `smooth_contract(.6, premium=.08)`. Evaluate the fixed drift b(x)=.48−x−.1A(x)−.6L(x)^2/(L(x)^2+.03^2) on 513 equally spaced points of [0,1.3]. Retain the original three reset positions and weights. Do not change the drift, noise, wall, numerical prediction grids or learning outcome.

Locate sign-changing drift roots with Brent's method using these fixed grid brackets. Report the derivative at each detected root, and classify a simple root by that derivative. The grid search is not a rigorous proof that no tangential or additional roots exist. Report analytic channel/drift derivatives and compare them with central differences at 23 fixed interior points on [.02,1.2], using h=1e-5 and 5e-6; the diagnostic check is max absolute derivative discrepancy <1e-6. Validate the observed boundary derivative and all finite output values. These numerical checks are not interval certificates.

For each reset support, report b(x), its side relative to the detected simple roots, and whether the sampled drift is strictly negative on [0,reset]. Only in that last case compute the deterministic reset-to-wall integral ∫dx/(−b(x)) and its associated cycle rate after adding h=.05. Otherwise label a finite deterministic wall-reaching time as not established; do not integrate through a drift zero or substitute stochastic first-passage time. The no-noise diagnostic is distinct from the actual noisy experiment.

Produce raw sampled channels/drift/derivatives, all detected root brackets and values, a concise report, and one two-panel figure showing channels and drift with the fixed reset positions. Plotting is explanatory and must not imply a measured biological trace, a newly trained architecture, a continuum error certificate or a general bifurcation theorem. Source identities, failures and costs are retained.
