# Frozen refinement addendum after the first transient replay

The initial protocol and its results remain unchanged. The first run passed positivity, mass, joint-state TV, upper-bound, and all declared scientific comparisons. It failed the <1% count approximation gates at t=1: medium/fine time discrepancy 3.7895%, 260/520 spatial discrepancy 2.6293%. The corresponding expected count is about .0025, so a small absolute error has a large relative effect. This addendum does not remove that endpoint or relax its threshold.

Before running the added grids, freeze this file and its SHA256. All model parameters, source prices, learned weights, baseline weights, common initial state, observation times, projections, and scientific comparisons stay fixed.

Additional meshes:

- Time refinement at 520 points/top1.3: dt=.00125,.000625,.0003125.
- Revised numerical prediction for this addendum: 520 points, dt=.000625.
- Finer reference: 1040 points, dt=.0003125.
- Spatial comparison: 520 versus1040 at dt=.0003125.
- Upper-bound check:1280 points/top1.6, dt=.0003125, same dx as1040.

Use the exact same prior implicit active step and deterministic queue. Build only the generator and price table for the larger grids from the bridge's unchanged formula and constants, omitting its unnecessary event-bin likelihood calculations. Require the compact generator builder to match the original bridge builder entry-for-entry at260 points.

Repeat the same probability gates and the same <.01 joint-TV and <.01 relative-count gates at every observation time and for every weight vector. Do not pool the early count endpoint with later observations. Archive original results separately; report whether this addendum closes the specific approximation gates without replacing the first failure.

Independently verify both the original primary run and the revised primary/fine-reference runs with sparse-LU killed kernels and renewal convolution. Preserve the original <1e-8 discrete agreement, <1e-10 truncation and FFT negativity thresholds. No new fitting is allowed.
