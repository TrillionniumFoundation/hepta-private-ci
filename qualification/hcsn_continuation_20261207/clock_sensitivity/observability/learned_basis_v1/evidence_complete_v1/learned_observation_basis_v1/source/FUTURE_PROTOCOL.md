# Fresh continuation rule, fixed before basis fitting and suffix generation

This is a new research continuation namespace:
hepta.pca-observer-fresh-continuation.v1.
It is not a native state-owner grant or an episode reset. The original
EventStream episode and member IDs remain bound to the restored capsule.
A new isolated research run forks that retained state; it cannot authorize
production re-consumption of an old request.

The two TRAIN prefixes and all 104 frames remain bit-identical. Use exactly:

| Retained TRAIN stream | New suffix RNG seed |
| --- | --- |
| 930823 | 940901 |
| 930827 | 940903 |

The suffix is frames [104,168). Start a separate NumPy default_rng at the listed
suffix seed. For each successive block of eight frames, then for each of the
four members in original order, draw one integers(0,2) event channel and one
uniform(-1,1) payload. Write payload plus write-indicator to that channel's
two slots in the first three frames of the block. Other channels are zero.
The first 104 frames are copied from the actual original TRAIN event bytes,
not regenerated. There is no suffix selection, rejection sampling or seed search.

Before any new input array is generated, all eight PCA bases and eight new
heads must be sealed. Retain all 16 earlier sealed legacy/fixed heads and
eight original frozen references. Use each arm on the identical new states,
events, physical label times, original output scales and both dt views.
Do not read any earlier revealed future file.

A single new cold process first restores each complete TRAIN-end capsule,
checks source/runtime/coordinate identities and the complete history prefix,
and advances the suffix. It must create/fsync an exclusive once marker bound
to all seals and this protocol. It writes full predictions/native states and
a prediction SHA seal before generating any new teacher labels. Teacher
RK4-10/RK4-20 agreement must remain <=1e-9. All original/fixed/PCA arms stay in
the result regardless of outcomes.

Before advancing, reject three explicit history violations against each actual
restored history: altered consumed prefix, changed episode, and a shifted start
clock. Each negative must reject with zero new kernel calls. This qualifies
the new input branch; it does not extend the old fixture-only qualification.

Primary local representation gate: PCA H must reduce both task-family MSE
by at least 10% versus each of refitted legacy H and fixed-random H at both
dt views for every original model seed and retained TRAIN stream. Its maximum
per-output paired-dt normalized discrepancy must be <=1e-4. All four H
combinations are required; there is no averaging away a failed seed.

Also report every PCA-H / PCA-ordinary family ratio and all frozen-reference
scores. A separate matched-backend accuracy gate requires PCA H <=0.9 times
PCA ordinary on both families/views for all four combinations and the same
mesh bound. This is an accuracy gate only: actual wall/kernel/read/learning
costs are separately reported, and no equal-total-budget or adoption claim
follows. Legacy/fixed baselines have fewer newly fitted projection parameters.

No old-capability retention test or native Dataset adoption occurs here.
The old online-learning 0/24 and fixed-projection H 0/4 remain unchanged.
The unresolved original launch's historic cost remains UNKNOWN. All known
new work is charged; no missing measurement is replaced by zero.
