# Independent review: 4+4 HCSN classifier

Reviewed source: `classifier.py` SHA256 `009cb5943077df9c0076f9d2db92bc2019ff561d6b53c68507b61d35a9f3cd4b`, pinned in `classifier_review_snapshot/`. This review does not edit the author's active source. The numerical source is pinned to `b647e64307c545197bc5ce32c0d48fce6e2df900aacb5b7f23e296a1a3b0c353` and geometry to `ef269b1af65d381b9471a59d25712c07478d3bc70ab553ef46c34c8fbe0af1a7`.

## Findings

1. **CE target contract needs enforcement.** `forward` checks finite shape `(n,10)` but does not require nonnegative rows summing to one. The implemented derivative `softmax(logits)-target` assumes unit row mass. A `2*one_hot` target is accepted but yields a wrong derivative: independent finite difference for offset[1] is −0.46241983158 versus returned −0.56454324914. Actual valid one-hot training labels avoid the issue. Recommended repair: require exact one-hot or nonnegative normalized distributions; alternatively use `target.sum(-1)*probability-target` if arbitrary target weights are intended. Do not silently renormalize labels.

2. **Checkpoint profile identity is not self-contained in the model file.** `save` binds compact parameter schema, topology and upstream source pins, but does not bind `arm`, `dt`, `discount` or `pricing`. The same NPZ may intentionally be evaluated under ablations, but an actual selected checkpoint needs a separately verified manifest or complete profile metadata. The parent training driver can provide this binding.

3. **Initialization has weak input sensitivity.** With initial scales=1 (or O(1) scales in this review), lower-to-upper input derivatives are small: live pricing around 1e−8 and frozen around 1e−12 on the reviewed diagnostic. This is consistent with repeated law→boundary→law attenuation. Training-only calibration of feature scales, reasonable initial cross-layer coupling, and explicit conditioning metrics are consequential. This is an optimization issue, not an adjoint bug.

4. **Constant pricing can be cached.** Frozen fields are independent of every supplied control, and all `fields_u` must be zero, which is correctly implemented. The current version still performs the same resolves for every step and example. A fair runtime comparison should allow the frozen baseline to cache its constant fields, while reporting actual measured implementation costs.

## Passed source and numerical checks

The compact parameter dictionary contains **206 trainable scalars**, plus 16 fixed normalization values. Raw inputs enter only the lower four cells. `direct` and `boundary` contain own-cell two-moment coefficients; only `level` crosses cells through the 16 lower-to-upper edges. Head features are exactly the two values of the four upper cells. Every reshape and reverse contraction was checked against these dimensions.

For `live/frozen × moving_boundary/current_control`, the independent script checks one normalized random direction per 11 parameter groups, plus one input direction: **48 directional derivative comparisons**. The largest `abs(fd-adjoint)/(1+abs(fd)+abs(adjoint))` is **1.8331e−11**. Small derivatives near machine resolution do not support strong relative-error conclusions; the values themselves are retained in JSON.

The dense value oracle independently constructs the entire active-plus-refractory transition matrix, including killed backward-Euler dynamics, reset injection and age shifts. It solves two ordinary dense Bellman systems without calling the producer's rate, solve, price or backward helpers. For controls −15,0,15 and all four arms, the maximum value difference is **1.2324e−14**. This validates the stated finite discrete event clock, not an exact continuous-time diffusion approximation.

Setting all interlayer edges to zero makes logits exactly independent of input and the returned input adjoint exactly zero. This checks that there is no residual raw-input or cross-moment bypass to the upper head. Frozen-pricing `initial_control` gradients are exactly zero. Finite-state probability mass errors are at most **4.45e−16** in the tested trajectories.

The classifier uses the explicitly lagged price-control schedule documented in its first lines. No simultaneous implicit-control fixed point is solved here; any separately qualified implicit operator must not be described as already used by this classifier unless its forward and reverse passes are integrated.

## Reproduction

`OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python review_classifier.py` regenerates `CLASSIFIER_REVIEW.json` against the pinned snapshot. It runs source qualification only, without fitting data, reading held-out labels or modifying model weights. Wall time on this invocation was 1.13 seconds; it is not a training-speed benchmark.

