# Finite-renewal qualification protocol

This protocol is fixed before executing the new tests. The implementation
requires NumPy and SciPy special functions. Tests use CPU float64, fixed RNG
seed `20261207`, and no neural-network training or hyperparameter tuning.

1. First passage: compare CDF to independent quadrature of its density for
   positive/zero/negative drift, including near-boundary and short-time cases.
   Require absolute error below `2e-9`. Check the density's Laplace integral
   against `exp[-beta(lambda)x]` at two positive discounts to `2e-8`.
2. Active density: compare the new nonnegative closed expression with direct
   time convolution of first-hit density and the killed transition density.
   Integrate the full active density over space and check active plus
   refractory mass equals one to `3e-8`.
3. Complete-state composition: at split `s=.31`, continuation `t=.11`, drift
   `-.35`, sigma `.6`, x `.4`, reset margin `.7`, delay `.2`, compose using
   independent active-state and refractory-age quadratures. Check both expected
   count and three active-density locations against one-shot evolution to
   `5e-8`. This checks actual physical time, with no discretization tick.
4. Initial ages: use finite active and age mixtures. Check before-release and
   exact-release atoms, retain initial refractory mass, and check total mass.
5. Independent Monte Carlo: simulate 100,000 renewal paths for drifts
   `-.45, 0, .35`, sigma `.7`, x `.4`, reset margin `.6`, delay `.15`, at times
   `.1,.3,.7,1.4,3`. Sample individual cycle first-hit times, not the collapsed
   nth-event formula. For nonzero drift use the inverse-Gaussian conditional
   hitting law, with the separate escape probability for positive drift; for
   zero drift use the Levy representation. Require every count and refractory
   estimate to lie within five measured Monte Carlo standard errors plus
   `5e-4` of the analytic result. Include one mixed active/age initialization.
6. Report exact second-event support: zero by time `d`, positive by
   `d+.02` for x `.1`, g `.15`, sigma `1`, drift `0`, delay `.2`. Do not call
   `d` an attained minimum; active first-hit durations are strictly positive.

All settings, errors, Monte Carlo estimates/standard errors, source hashes,
dependency versions, and gate outcomes are written to one result JSON. No
raw path dump is required because the seeded simulation is cheap to reproduce.
