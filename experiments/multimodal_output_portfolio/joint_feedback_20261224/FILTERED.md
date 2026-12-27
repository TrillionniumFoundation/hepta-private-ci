# Control experiment with grammar filtering at delivery

This is a development stage. The uniform and training-frequency tuning baselines
and partial training traces are known. Neural tuning scores have not been opened.
Keep 26 through 34 reserved until an additional test protocol with checksums.
Use [the fixed task](SYNTAX.md), all three training seeds as a uniform mixture
of separate runs, [all three full-input bodies](SYNTAX_TRAIN.md), no seed choice.
Keep speaker-balanced data. Use the tuning subjects to calibrate controllers.
Report overlapping and novel 16-character and suffix strata on tuning data.
Reweight each stratum within speaker. A four-subject resampling range is a
description of these four people, with no population guarantee.

## Asset and filtration

1. The first four ticks initialize a uniform *latent-slot* law conditional on
   available text, the last available image, the training mean energy and the
   average visible movement. The physical endowment is fixed thereafter.
   The text law filters on subsequent letters while observations are paid.
2. At each date buy additional positions in the offers from that date. Each
   physical offer is the residual network prediction. Each text offer is the
   product of learned slot laws conditional on visible letters. At delivery,
   update each held text component separately with the current color restriction.
   This is a contractual update within a holding. It keeps the nominal amount
   fixed, it does not update component indices as a Bayesian mixture. Keep
   1/64 of each learned offer in the conditional uniform grammar. Count all
   latent sequences giving the same observed target. Use the conditional
   **whole-string** logarithmic loss. Also measure legal joint mode, legal
   mixed and marginal decisions separately. Only the probability score enters
   the pricing problem.
3. Divide text log loss by the training speaker-weighted equal-date uniform
   expected log loss. Divide the physical MSEs by the three training errors of
   the initial physical endowment. Preserve the four cumulative observation
   fees, per-head prices, 15 production units, one observation unit, Q24
   rounding down, half weight on the worst loss, 1/8 on each loss and previous
   charge convention. Either stop, expire or add another offer. Decide first
   and reveal the uniform deadline after paying. Even an early stop is evaluated
   against the same exogenous reference clock.
4. For a common signal on all arms, encode one bit at each date. Compare the
   last observed scalar rms-like activity (mean log energy over four subblocks
   plus ten times mean movement) with its within-history training median. Use
   speaker weights and put equality in the lower half. The history code h
   gives reference risk weight (h+.5)/2^t at calendar expiry t = 1 to 4.
   Keep the original bounded-slope ratio 4 primary, .4 and 2 exponential
   secondary. Include the same adaptive choice calibrated to mean return
   as a risk-neutral control. The preference law is imposed, not estimated
   from human feedback.

## Comparable actions

Compare keeping the initial endowment and stopping, a no-purchase grammar reader
with free choice of causal stopping, a calibrated shared schedule, an initial-bit
schedule and fully adaptive controls. Fit the three schedules under bounded loss.
Fit the adaptive one again under neutrality. Keep all controls, even if they
agree. Fixed observation schedules can still buy evolving causal content. For a
stronger comparator also solve the shared and adaptive controls with the cheap
conditional grammar alone, last available image, training mean energy and
average visible movement. A second version replaces mean energy with the last
visible energy (including the missing-value convention). No forecast head
receives hidden targets. The law at expiry is common to both alternatives.

Enumerate admissible stopping trees and minimize by convex supporting planes
with feasible dual checks on continuous shares. Reprice the Q24 rounding. Check
calibration losses per head, common-clock risk order, actual HIA payments and
missing future reads. Joint training of encoder weights is a separate question
from solving the calibration control problem. Neither the tuning performance
nor the numerical gap proves a population or a network optimum.
