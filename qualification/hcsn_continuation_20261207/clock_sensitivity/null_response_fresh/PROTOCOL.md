# Frozen fresh two-trajectory response mechanism DEV

The complete exposed diagnosis is sealed at ca2d0b2622b50d28ae01cd2fa89ec29791c2a4ab.
It showed that matching markers/timing while clearing payload reduced common
drift, whereas the empty-fast ablation usually failed. Ordinary linear was
stronger than HCSN after the same intervention. These findings are the explicit
development source of this candidate, not a fresh result.

## Frozen models, heads, and interpretation

Use HCSN, ordinary tanh, ordinary linear; original model seeds 860201/860203,
theta=1. Reuse both original and changed-metric heads from the geometry training
archive without retraining, normalization, tuning, or validation selection.
The original head used ridge 1e-4 and mesh penalty 10 on 64 TRAIN episodes.
Changed metric used the same data/freedom and TRAIN-only covariance metric.
Its primary status is fixed here from exposed diagnosis; original-prior results
remain a predeclared secondary control. Do not choose the better prior on fresh
data. All three backends receive exactly the same transformation.

For each observed stream run two actual trajectories from identical frozen
initial states: real input, and input with payload channels 0/2 zeroed while
markers/timing remain unchanged. The reference generation API accepts no target.
Its slow values are zero; ages equal observed real ages. Evaluate raw prediction
and real-minus-reference with the same frozen head. Direct raw-feature difference
must agree within 1e-10. No heldout mean, target-derived offset, or added query-time
feature enters the correction. In these two world equations the true zero-payload
response is zero; this domain premise is not a universal agent property.

The original 116 stored coefficients remain frozen; difference uses 104 active
coefficients because intercept and pure ages cancel. This is an explicit output
restriction plus two states, not single-cell intrinsic memory. No R update occurs.
The reference branch would also require differentiation in any later R learning;
this study does not claim such a learner has already been implemented.

## Fresh instances, time shift, and event intervention

Seal all source and existing head hashes in one process before a separate cold
process generates normal population 900137 (128 episodes). Create its paired
extra-write stream with seed 900139, using the prior declared three-step write
at bin 35 with jitter -1..1, random channel and bounded payload. Same target
world equations and event generator; these are new instances, not unseen task
families. Read at .8/.95/1.4/1.55/2./2.3 seconds on actual dt .025/.0125 meshes.
Seen stratum is .8/1.4/2.; new interpolation .95/1.55; new extrapolation 2.3.
All targets are independent of encoders. Verify RK4-10 against RK4-20 on the
first sixteen episodes within 1e-8, and identical pre-intervention .8 histories,
states, and outputs across the paired cases.

Retain raw and response for both priors, all seeds, times, coordinates, meshes
and regimes. Report MSE, squared bias, centered error and mesh differences.
For each prior separately, keep the earlier utility requirements: at least 10%
mean NMSE reduction in each world/regime, no mean-over-seeds time/coordinate
MSE above 1.05 of its raw baseline, and all individual mesh NMSE <=1e-4.
Report individual regressions even when aggregates improve. HCSN-specific utility
additionally needs 10% mean advantage and 5% pointwise retention against both
ordinary response controls, plus total measured encoding cost no larger than
either ordinary control. Failure of any part remains a failed utility claim.

## Fully charged compute, state, and cache

Each model/regime executes real, matched, matched, real in that order (ABBA),
using two repeated calls per trajectory. Assert bitwise deterministic features.
There are 24 unique two-mesh checkpoint encoders, 48 actually executed encoders,
zero new fits and zero state updates. All replay work is part of study cost;
report two measured candidate totals and their ratio to the equally repeated
ordinary controls. Two timing pairs are descriptive, not a confidence interval.
The inherited eligibility implementation allocates a same-size zero tangent and
performs its arithmetic; dtheta=0 does not make this overhead disappear.

Per independent online trajectory maintain HCSN 448/480 fast floats or ordinary
448, plus 8 slow floats and 2 booleans; tangent workspace doubles fast allocation
in this implementation. Count saved checkpoints, copied arrays, NPZ payload bytes,
serialization time, head time, target generation time and whole-process time.
The previous exposed head fits, geometry construction, parameter learning trials,
reference encoders and caches remain development costs in their original records;
do not characterize the reused heads as trained for free. No old UNKNOWN request
is duplicated and no old six-seed qualification or confidence interval is filled.
