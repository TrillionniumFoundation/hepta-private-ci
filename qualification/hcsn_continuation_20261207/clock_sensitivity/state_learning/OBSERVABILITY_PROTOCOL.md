# One-dimensional state-learning preparation

The complete previous dynamic DEV failures are sealed at `ba818994`.
The original six-seed clock qualification still has one UNKNOWN request.
Nothing here changes either result or reads new state-learning holdout data.

## Why this is a different question

At theta=1, a fixed reservoir exposes only a 24-dimensional feature projection.
Its empirical numerical rank and the portion of the parameter eligibility
outside the current feature span measure local opportunities for changing that
representation. They do not prove global reachability or impossibility. In
particular, poor readout error alone cannot establish irreversible information
loss. For the separate ordinary Hold state, two histories sharing their last
write and age can have different earlier impulses and hence different linear
world states; that exact ambiguity explains why a last-value-only memory cannot
solve the dynamic target completely. No corresponding impossibility theorem
is assumed for the nonlinear HCSN state.

## Fixed parameter direction and common information

Use HCSN, ordinary tanh and the previously defined ordinary linear reservoir.
Each receives exactly one trainable scalar theta in [0.5,1.5], initially 1,
with R(theta)=theta R0. For ordinary linear, R0 includes its previously fixed
normalization; do not renormalize away theta after an update. Both original
hidden seeds 860201/860203 remain. These choices precede this diagnostic.

Use the first 64 trajectories of the already observed 256-trajectory training
population 900101, and its original three query times and two real meshes.
The four joint target coordinates are the two original dynamic families, two
coordinates each. The common four slow values/ages are unchanged. A joint head
has 29 x 4=116 fitted coefficients; one theta makes 117 free coefficients.
There are 56 frozen input normalization constants and four frozen training
target RMS constants, shared across later theta updates. The original raw
input and target NPZ are read under their manifest hashes, never regenerated.

## Fixed objective and derivative check

One readout fit uses standardized features, ridge 1e-4 (excluding intercept),
and mesh penalty 10. There is no grid of readout hyperparameters. The objective
is mean squared normalized prediction residual, plus ridge/4 times the sum of
squared feature weights, plus 10 times the mean squared coarse/fine normalized
prediction difference. Feature/target normalization stays fixed at theta=1.

The forward eligibility accepts input, state and theta but no target or reward.
Credit is computed outside it. At the unique quadratic readout optimum, the
envelope derivative of the profiled objective uses the eligibility and fixed
readout weights; the optimum's head derivative cancels by stationarity. Check
this full profiled derivative against theta +/-1e-4, with heads refitted at both
points under the same frozen normalization. Accept absolute error <=1e-7 or
relative error <=2e-4. Feature eligibility must match central differences within
relative error 2e-5. Theta=1 features must reproduce the previous raw features
within 2e-14. Retain every diagnostic fit and encoding in the cost ledger.

## What the following learner must preserve

The subsequent protocol will use this same one-dimensional direction and fixed
objective, at most eight accepted projected updates and three bounded line
search attempts per update, with identical budgets for all three backends.
HCSN retains the original global rate admission for bounded drive +/-30, hence
probability positivity/mass; parameter updates cannot silently change substeps
or clip rates. Its feedback-map finite-horizon bound must be recomputed at theta
and at the interval endpoint; it is not called a contraction certificate.
Ordinary tanh stays bounded by its tanh proposals. Ordinary linear's proposal
state infinity gain is at most 0.5+1.5*0.25=0.875 throughout the theta interval.

An update must retain measured per-coordinate coarse/fine normalized output
difference MSE <=1e-4. Validation retention and fresh-data decisions will be
sealed separately before any new population is generated. The exact ordinary
Hold memory owner remains immutable across actual R and head publications;
this proves only that API's noninterference, not global optimizer stability.
