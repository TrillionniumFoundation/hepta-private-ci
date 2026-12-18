# Calendar-time reset and refractory renewal qualification

This increment implements `REFRACTORY_RENEWAL_CLOSURE.md` for a deterministic
piecewise-affine forecast. It maintains active cohorts, a positive release
margin, a fixed refractory interval and an event-intensity Volterra equation.
Spatial first-hit laws use continuous-time killed kernels. Time integration
of the renewal equation is a separate numerical approximation.

The independent sampler uses the inverse-Gaussian mixture for constant-drift
first-hit times. With `c = sigma^2 Z^2/(2x)` and
`d = |a| + c + sqrt(c) sqrt(2|a|+c)`, the small root is `x/d`; select it with
probability `d/(d+|a|)` and otherwise use `x d/a^2`. At `a=0` the small root
is a Levy draw. Positive drift also escapes with probability
`1-exp(-2ax/sigma^2)`. This form avoids cancellation as drift approaches zero.
Given survival to a boundary knot, rejection sampling from the free Gaussian
with acceptance `1-exp(-2xy/(sigma^2 h))` gives the killed endpoint density
conditional on survival. The next segment then uses the Markov property.
Rejected proposals are resampled; no trajectory is discarded.

Five development tests cover flux, constant-drift cohort indexing, independent
renewal moments, translation, a horizon before release, unsupported grids,
and exact-event samples including zero and near-zero drift. The development
receipt is retained. The frozen formal panel uses different parameters,
three affine and two changing-slope paths, four time grids and a second
spatial grid. Every attempt is saved before the next one runs.

Formal run after source/protocol publication:

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python qualify_renewal_transport.py \
  --source-commit FULL_FROZEN_COMMIT \
  --output renewal_validation/run_v1.json
```

The 100-digit affine reference adds hitting distances in Laplace space.
The independently sampled count histogram provides a separate check.
Sampling confidence and numerical refinement tolerances are distinct;
neither proves an error bound for all quadrature. This prototype does not
expose recurrent gradients, trainable refractory times, stochastic feedback
boundaries or a large-model benchmark. No runtime comparison is asserted.
