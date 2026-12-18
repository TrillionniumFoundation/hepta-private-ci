# Fixed-diffusion execution profile

The parent module's `FixedDiffusionBoundary` computes the same finite killed-
semigroup quadrature as `MovingBoundary`, with fixed diffusion, time knots, grid
and cutoff. It preserves derivatives with respect to every boundary knot, the
initial state and the physical drift. Sigma and time-knot gradients are explicitly
outside this profile.

For a shared center `c`, the algebraic identity is

\[
k_a(y\mid x)=
\exp\!\left[-a(x-c)/\sigma^2-a^2h/(4\sigma^2)\right]
k_0(y\mid x)
\exp\!\left[a(y-c)/\sigma^2-a^2h/(4\sigma^2)\right].
\]

The initial delta uses the existing stable dense kernel. Internal transport is
`((density * weights) * left_factor) @ cached_K0 * right_factor`; target weights
are not multiplied a second time. Local hit/survival/discounted-hit functions and
the probability-mass checks are retained from the qualified implementation.
For zero discount, the cached variant also reuses the exact identity `G=F`
instead of evaluating the same local expression twice. Reported gains for that
case include this common-expression reuse as well as kernel caching.

Shared matrix multiplication remains **O(batch × nodes²)** per interval. The
change removes repeated batch-sized matrix exponentials and their large backward
intermediates. Zero-drift matrices require construction time and persistent
storage; those costs belong in a performance comparison.

## Numerical and cache boundaries

Both diagonal log factors are bounded in magnitude by
`abs(a)*grid_radius/sigma² + a²h/(4*sigma²)`. If any internal interval exceeds 32,
the entire call uses the original dense algorithm. Initial-contact rows also
select that algorithm so its inactive-state and zero-gradient semantics are
preserved. The threshold limits exponential range; it is not a uniform proof of
gradient accuracy over all accepted parameters.

Fixed profile tensors are owned copies. Nonpersistent profile snapshots follow
module device transfer and detect incompatible state loading or in-place profile
changes. Construct a new module for a changed sigma, time grid or quadrature;
do not train the cached matrices. Float64 is required.

The dedicated test suite compares all supported gradients and values to the dense
implementation, checks scalar NumPy finite differences, and exercises fallback,
initial contact, zero drift, both sides of the gauge threshold, and cache-profile
mutation/loading. Tests must pass before recording performance for a frozen source.

## Frozen microbenchmark

`protocol.json` fixes six cases: batches 1/32/128 crossed with discounts 0/0.7,
96 spatial nodes, eight time intervals, and sigma 0.25. Each case records both
module-construction costs, two warm-up calls per implementation, and seven timed
pairs with fixed-seed randomized order. Each timed call creates differentiable
input tensors, evaluates the risk and obtains reverse gradients. It does not
perform an optimizer update or include a complete training pipeline.

Run into a fresh directory from any working directory:

```bash
python research/hcsn_moving_boundary_20261218/fixed_diffusion_validation/benchmark.py \
  --output /tmp/hcsn-fixed-diffusion-new
```

Existing output paths are rejected. Source hashes are captured before and after
execution, every case is written separately, and exceptions retain partial output
and a failure record. The summary distinguishes construction, warm-up and timed
forward/backward costs. All equivalence checks and timings must be reported,
including cases that do not benefit from caching.

This benchmark concerns one implementation bottleneck. It does not establish new
network capability, superiority to another architecture, HIA/GPU performance, or
training time to a specified quality. A separate unchanged-data, unchanged-update
learning replay is needed to assess the effect in the supplied training loop.
