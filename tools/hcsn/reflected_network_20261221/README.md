# Coupled reflected network and its reverse pass

This is a separate, qualified eight-cell research network with 166 trainable
controller/readout parameters and fixed physical constants. It connects the
new reflected analytic phase fields to the boundary controller, finite-volume
probability law, deterministic refractory queue, and ten-logit readout.

The profile is
`hepta.hcsn.reflected-network.fixed-physics.8cell-166parameter.research.v1`.
The numerical fields and law are imported from
[`reflected_boundary_20261221`](../reflected_boundary_20261221/README.md).
That profile's numerical implementation and the original `hcsn_qvi.rs` are
unchanged by this network execution.

## Recorded execution status

The frozen CPU execution passed 750 whole-network and 134 local derivative
comparisons, then completed 24 full-parameter SGD updates from the explicitly
transferred numerical initializer. All 76 body and 90 readout parameters changed.
Development CE changed from .8831609066 to .8798503951 and correct predictions
from 1135 to 1138 out of 1495. Fit CE also decreased, while fit correct predictions
changed from 195 to 194 out of 256. This is one warm-start pilot on an exposed
development set, without a matched architecture or from-scratch comparison.

The [result report](RESULT_REPORT.md), [independent saved-data audit](SAVED_RESULTS_AUDIT.md),
[comparison scope](COMPARISON_SCOPE.md), and [full raw archive](RAW_RESULTS.zip)
contain the measured work and evidence boundaries. The archive has 76 members
and SHA-256 `94472892e6683380c82bc417c800b60b46fc2dcfd6655386feb2acaa89803dcd`.
Its source snapshot includes the original pre-execution README; this status
section was added afterwards. Frozen numerical sources and raw results are retained.

[STATIONARY_VERIFICATION.md](STATIONARY_VERIFICATION.md) separately proves the
single-cell, fixed-environment delayed-impulse control result. It does not
assert optimality of this learned moving-boundary network.

[BOUNDARY_COST_SENSITIVITY.md](BOUNDARY_COST_SENSITIVITY.md) proves strict
cost/threshold monotonicity and a differentiable inverse when the physical
upper wall is fixed. That parameterization differs from this fixed-L network.

[GLOBAL_COST_RANGE.md](GLOBAL_COST_RANGE.md) identifies the complete compatible
cost range: the fixed-wall cost function is a smooth decreasing bijection from
thresholds below reset onto `(K_min,infinity)`. When the reset is nonnegative,
every positive intervention cost has a unique compatible threshold. It also
derives the large-cost inverse and its derivative limit without a numerical run.

## Explicit initializer and parameter layout

`Network::from_research_initializer([f64;166])` is the only construction
interface. An owner may explicitly transfer numerical values from an old
parameter array, but the transfer is **initialization**, not model compatibility.
The new upper reflection, Call normalization, phase fields, and boundary
arithmetic change the resulting model. This code has no HCSNQ001 byte decoder
or production checkpoint encoder.

For a standalone qualification driver, a convenient initializer file contains
exactly 166 little-endian binary64 values, or 1,328 bytes. The driver must check
the exact length, record its hash and source, and call the explicit constructor.
The file is a research input, not a newly standardized model wire format.

All intervals below are zero-based and half-open:

| Indices | Meaning |
|---|---|
| 0–20 | Four lower cells' five input weights |
| 20–28 | Eight drive biases |
| 28–44 | Eight Call/Risk raw gains, transformed by softplus |
| 44–52 | Eight self-boundary weights |
| 52–68 | Four upper cells' four lower-boundary weights |
| 68–76 | Eight raw initial boundaries |
| 76–156 | Eight features by ten output readout weights |
| 156–166 | Ten readout biases |

All values must be finite and effective gains strictly positive. No physical
parameter, grid spacing, time step, reset level, or refractory duration is learned.

## Network timing and state

Each step computes all eight observations and drives from the same old state.
Lower cells receive the current five-dimensional input. Upper cells receive
the four normalized old lower boundaries. The Call contribution is negative,
the Risk contribution positive, and both have positive softplus gains. Self
and cross-cell coefficients remain signed unconstrained research parameters.

The controller target is algebraically `LOW+SPAN*sigmoid(drive)`, evaluated
from the nearer endpoint: `LOW+SPAN*s` for `s<=.5`, otherwise
`HIGH-SPAN*(1-s)`. This prevents a saturated target from rounding one ULP above
the strict field domain without clipping. Initial boundaries use the same
formula. Velocity is `RELAXATION*(target-old_b)`.

The reflected law updates all cells with those velocities. The readout features
are the mean of the **post-step** normalized upper four boundaries followed by
their final values. Affine readout weights produce ten logits. Event counts and
returned-upper totals are diagnostics; the VJP currently seeds logits only.

The probability state contains boundary, active bins, remaining-age bins, and
the original storage slot for escape. Escape is required to remain exactly
zero and is not a variable in the new profile's differential state.

## Native API

A Rust driver placed in this directory declares:

```rust
#[path = "../../../codex-rs/hepta-neuron/src/hcsn_qvi.rs"]
mod hcsn_qvi;
#[path = "../reflected_boundary_20261221/reflected_ops.rs"]
mod reflected_ops;
mod network;
mod reverse;

use network::{Network, TraceMode};
use reverse::Linearization;
```

The central calls are:

```rust
let network = Network::from_research_initializer(parameters)?;
let omitted = network.forward(&inputs, TraceMode::Omit)?;
let linearization = Linearization::new(&network, &inputs)?;
let primal = linearization.primal();
let gradients = linearization.pullback(&logit_cotangent)?;
```

`Forward` contains `profile`, final `state`, `features[8]`, `logits[10]`,
`event_count[8]`, `returned_upper_total[8]`, mass/positivity diagnostics, and a
possibly empty `trace`. A retained trace stores each post-step state together
with old-state observations, drives, targets, velocities, events, and upper
returns. Omitted and retained forward modes perform the same arithmetic.

`Linearization` privately binds the trace to the immutable network and input
borrow. `primal()` exposes a shared reference. `Gradients` contains all 166
parameter cotangents, `T` rows of five input cotangents, and
`reverse_steps=T`. The constructor performs one retained forward plus the
initial-state reconstruction used by reverse; the owner must time the complete
operation when reporting costs.

For independent qualifications, same-crate helpers are available as
`reverse::reverse_law::{StateCotangent,deposit_derivative,law_pullback}` and
`reverse::reverse_phase::phase_pullback`. The law helper accepts a valid old
state, matching next state, velocity, and next-state cotangent, and returns the
old-state cotangent and velocity cotangent. Its upper-return diagnostic is not
seeded as an extra objective. The phase helper accepts Call/Risk seeds and
returns the boundary, active-mass, and age-mass cotangents for one cell.

`local_checks::run(output_dir)` is a separate qualification entry point. It
requires an existing output directory without its two artifact filenames and
returns `(summary_json, passed)`. The fixed base state has positive active and
age mass, top active mass `.4`, and positive age-zero release. Three paired
mass-zero probability directions include transfers between active and age
states. Law probes also perturb all boundaries and independent velocities.
Six law transpose checks and 128 phase checks use actual native central
differences at `1e-5` and `1e-6`, with the declared scaled-error gate `5e-6`.
The phase probes separate both channels, each cell's boundary dependence, and
probability dependence. They produce `local_checks.csv` and
`local_checks_summary.json`, with all forward/observation/pullback attempts,
successes, numerical failures, invariant extrema, and time before summary
serialization. The enclosing owner must record complete time including all
output writes. On completion there are 13 eight-cell law calls, one law
pullback, 256 phase-observation calls, and 16 phase pullbacks. No network
initializer, dataset, or training update is used by these local checks.

## Reverse implementation and qualification scope

The reverse pass performs a single backward sweep through the retained trace.
It includes readout and mean/final timing, the new-frame reset derivative,
relative drift `mu-v`, reflected top return, lower-event queue entry, FIFO
release, phase boundary dependence, signed gain chain rules, old-frame layer
coupling, and both initial-boundary and initial-deposit dependence. It does not
call the old model, old phase fields, JVPs, or finite differences internally.

With fixed grid and cell counts, time is linear in sequence length. The retained
primal occupies `O(T)` memory; auxiliary reverse state has fixed size apart from
the requested `T*5` input-gradient output. This structural cost statement is
not an empirical training-speed result.

The phase pullback uses analytic derivatives of the continuous field formulas.
The sealed native Call evaluator uses a finite Taylor remainder and an
implementation branch. Those approximations, ordinary rounding, and sigmoid
saturation prevent an assertion that the literal native program is an exactly
globally twice differentiable real function. Qualification must compare the
reverse result with the actual new forward, including small-step and
near-knot checks. A finite-difference agreement is numerical evidence within
its tested domain, not a global conditioning or convergence theorem.

`PROTOCOL.json` records the fixed architecture and qualification recommendations.
The execution owner must freeze exact cases, all source/input hashes, numerical
tolerances, and full timing/counter conventions before the first qualification.
No scientific model execution or training was performed while writing this
core. Availability of a VJP does not establish trained quality, useful spiking
behavior, global stability, scalability, or superiority over another network.
