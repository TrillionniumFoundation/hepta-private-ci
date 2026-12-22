# Original-price reset-mixture bridge: fixed exploratory protocol

Date: 2026-12-04 (America/New_York). This is a synthetic, CPU-only numerical
study of a newly defined neural extension of published He–Xiong prices. It is
not biological-data confirmation, a new closed-form financial reset solution,
or a financial-operator-versus-generic-operator superiority test.

## Fixed source and neural model

Use unmodified `contract-edit/contract_edit.py` and
`theory/he_xiong_reference.py` from the frozen prior HCSN study. Retain source
paths and SHA256 digests, and include the two exact dependency snapshots.
Use `smooth_contract(recovery=.6, premium=.08)` and its endogenous boundary,
original equity E(x)/B and same-liquidity-discount debt shortfall L(x).
Define the already documented neural force

    H(x) = x + .1 * E(x)/B + .6 * L(x)^2 / (L(x)^2 + .03^2)
    dX = [.48 - H(X)] dt + sqrt(2*.004) dW.

The original financial paper does not prescribe this drift or any reset law.
Absorb at x=0, hold for fixed h=.05, then draw reset from support
`[.15,.40,.65]` with true probabilities `[.25,.50,.25]`. No input, price,
noise, support, boundary or refractory parameter is trained.

## Spatial approximation and observations

Use a positive tridiagonal continuous-time Markov chain on x=i*dx with
absorption at zero and a reflecting numerical top at 1.3. Exponentially fitted
birth/death rates approximate the above drift and diffusion; matrix
exponentials solve each finite-grid model. Finite-grid accuracy is separate
from the accuracy of the original closed-form price evaluations.

Read exact event-bin probabilities for 80 bins of width .1 in active time,
followed by an administrative-censor atom at active time 8. A fixed .05 hold is
added to reported physical intervals. The observations contain the known
post-reset interval identity, not just a terminal state after hidden resets.

Use N=520 to generate all observed categories, N=260 for fitting and primary
prediction, N=130 for a coarser resolution check. A separate N=640 grid with
the same dx=.0025 and top 1.6 checks the truncation boundary. All reset support
points are exactly represented in each grid. No source arrays are trained on.

## Fixed fitting and controls

Seeds 65161, 65167, 65171; each has 8,192 training intervals and 32,768 held
intervals, sampled independently from the frozen fine-grid mixture. Fit only
the three reset weights, from a uniform initialization, using the convex
categorical likelihood and analytic derivatives. Report the all-coordinate
Frank–Wolfe objective-gap bound; require <=1e-8 nat/interval. The independent
reference is mixture EM on the same observed-category objective.

Construct an oracle control supported only at the two outer reset points,
with weights chosen to match the true mean active cycle time exactly on the
fine grid. This intentionally grants the control the true limiting rate. It
tests whether preserving that rate also preserves event dispersion, original
price rewards or conditional transition laws. It is not a data-limited
competitor.

Evaluate training and held NLL; full population event/censor TV; killed state
transition TV at active times 1, 3 and 6 after projection to common spatial
bins of width .1; limiting regenerative rate, cycle variance and count Fano;
and stationary original equity/debt-loss readouts. Readouts during refractory
are the actual values at x=0. Derive rewards both from the backward Poisson
equations and from the forward occupation measure, independently checking
mass normalization and agreement.

## Acceptance and reporting

Numerical implementation checks: nonnegative generators/kernels; probability
mass error <=1e-10; all-coordinate optimization gap <=1e-8; EM/SQP objective
difference <=1e-7; backward/forward reward difference <=1e-10; and the oracle
control's rate difference <=1e-12 relative to truth on the same grid.

Discretization targets: 260-vs-520 event-distribution TV <=.005 and relative
cycle-moment changes <=.01; 1.3-vs-1.6-top event TV <=1e-5 and relative
cycle-moment changes <=1e-5. Preserve any failures.

Research endpoints are not guaranteed: report each held improvement and each
transition/reward/Fano discrepancy, including any seed failing to improve.
Do not change supports, force, noise, sample sizes or thresholds after results.
The main conclusion requires the learned reset law to improve the finite-time
transition and/or renewal-reward mismatch; solver success alone is insufficient.
