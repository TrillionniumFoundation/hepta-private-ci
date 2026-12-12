# Endogenous reset-boundary QVI qualification protocol

Written before running `qualify.py`. This is a new continuous-time benchmark,
not a rerun or rebranding of the earlier finite-grid reset values.

The 48 primary contracts are the Cartesian product of two drifts (`-.3,.2`),
two volatilities (`.35,.8`), two discounts (`.2,.7`), two net reset costs
(`.08,.5`), and three reset/delay pairs (`.5,0`, `.5,.15`, `-3,.5`). The reward
slope is fixed at 1.3. The matrix deliberately includes release directly into
the stopping region. All numeric records are retained.

For each contract, check the declared QVI on 101 states, value/smooth fit,
refractory matching, and an independent killed-Brownian first-passage/occupation
quadrature oracle at three active initial states. The oracle constructs renewal
values from kernels and does not import the Lambert formula. It also prices
three competing threshold policies at the physical reset level, so the chosen
boundary's value must dominate those policies within integration error.

Central differences independently recompute the optimum for changes in cost,
running-reward slope, and physical reset level. Compare both threshold
sensitivities and the envelope identity `dU/dc = -J`, at two step sizes.
Source-target cost compilation must recover each positive-gap and repeated-reset
contract. The protocol includes branch junctions and the small-cost/zero-delay
conditioning limit. No time stepping, finite-grid surrogate, or Monte Carlo is
used as the claimed exact solution.

Absolute primary limits: `3e-10` for QVI/equation residuals, `5e-8` for the
continuous-process oracle, `3e-5` for finite-difference derivatives, and `3e-8`
for competitor dominance (to account for quadrature). The numerical checks
illustrate the analytic verification theorem; sampling itself does not prove
the global QVI or dominance over every admissible policy.

Results are written once to `RESULTS.json`; the script refuses to overwrite.
