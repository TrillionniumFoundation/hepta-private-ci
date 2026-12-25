# Calibrating the initial output and pricing physical adjustment separately

The previous program's observed gain over late delivery did not imply an
advantage over holding the first observation. This is an exploratory study
using the now known first 26 Lombard lists and GRID training/development.
Do not open any other recordings or use unmeasured future features. No
biometric linkage, identity conditioning, corpus flags at inference or
public scores by group.

## Split

Assign the first trial's 26 ordered sentence lists cyclically to five
folds. Always include the original 7,680 GRID training rows when fitting a
calibrator. Give GRID and Lombard half of training mass each. Within GRID
give each train talker equal weight. Within Lombard give each included list
equal weight, then each person, each of four strata and each row in stratum
equal weight. Report predictions only on lists excluded from each fit,
plus both GRID development sets using all 26 lists for fitting. Inherited
GRID parameters depend on GRID training only. Use all original three
paired recursive learned-slope models in ORIGIN, never pick a seed by
evaluation. Do not merge disclosed lists into confirmation.

## Frozen decoder, new state

Compare (a) the time-zero physical measurements, (b) fixed GRID marginal
linear regression, (c) cross-modal ridge with both corpora, (d) local
linear regression with a deterministic 3 by 3 by 3 lattice of overlapping
features per sample and the same inputs. As a separate nonlinear check
include a distance-weighted k-nearest-neighbor predictor. Standardize x
using the original training measurements only, compress extreme values by
asinh and use a constant in both regressions. Fit weighted output mean
squares with a fixed ridge of 0.001 on nonconstant coefficients. Local
centers are -2,0,2 on each compressed axis. Use product triangular weights
extended constantly at the edges with a linear slope term in each coordinate
relative to the center. k=64, inverse square-root softened distance weight
with floor 0.1 times the training row mass. Include all ties at the last
distance. No choosing examples by identity or excluding exact matches from
training set valuation. Use (d) as the candidate initial state. Clip each
physical prediction to its valid range. Use the original grammatical prior
for passive alternatives. Charge elapsed fees. Include a model-only
baseline that retains the ORIGIN recurrence without recalibration.

For each fit, update the initial value and keep the neural time schedule,
integer orders, grammar, proposal residuals and paid gates fixed. This is a
decoder adaptation. Trading cannot react to the new physical measurements.
Use Q24-compliant head fractions 0, 1/4, 1/2, 3/4, 1. For each h center
the neural physical proposal on (d), clip, subtract (d), and multiply the
result by the head fraction before cumulation. The unexercised part of
inventory holds (d) and still pays its original fee. Text always trades in
the neural arms. Compare four adjustment rules:

1. hold the new physical state without any physical adjustment,
2. apply all neural adjustments,
3. minimize physical mean squares on the 125-point grid,
4. maximize the common recursive value on that grid.

For comparability train the fractions with the paid signal declined and
the same root law on the pooled weighted training distribution. For the
recursive rule use exhaustive enumeration for each seed with the original
four-stage information tree. Break exact objective ties by first occurrence
in lexicographic order. Compare no purchase under all rules, then apply the
frozen optional fee decision from ORIGIN to both the unadjusted network and
rule 4 for a transfer check. Also disable the same rule's exchanges holding
inventory fixed. Preserve the predeclared choices even if physical holds
and simple controls win. Confirm the selected training price by an
independently coded scalar tree recursion. Distinguish finite exact pricing,
within-training optimality, procedural cross-fitting, and population utility.
