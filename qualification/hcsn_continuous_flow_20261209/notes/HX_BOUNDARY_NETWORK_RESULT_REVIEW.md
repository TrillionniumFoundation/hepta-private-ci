# Independent result review: 26-parameter HX boundary network

## Verified result

The first frozen qualification succeeds. It implements an actual CPU
float64 Torch graph with four stationary HX feedback cells in two layers,
18 affine/readout parameters and eight raw gain coordinates. All **816
full-network finite-difference comparisons**, **96 independent block
comparisons**, **9,918 saved-solve invariants**, and **eight declared
refusals** pass. No optimizer update or dataset training was part of this run.

The independent saved-evidence audit also passes on its first execution.
It verifies all 25 source pins, reconstructs all 102 finite-difference
columns from their saved plus/minus outputs and exact registered step sizes,
checks the complete 8-by-34 Jacobian at all three steps, and recomputes every
one of the 912 numerical gates. It imports no Torch, candidate or oracle and
does not perform a new model forward, reference solve or fit.

## The BP path is complete for the declared parameters

The 34 differentiated coordinates consist of 26 model parameters and the
eight input values in the fixed 4-by-2 batch. All 26 parameter columns have
nonzero observed sensitivity somewhere in the output Jacobian. In
particular, all eight raw-gain columns are active: their largest absolute
derivatives range from 0.0065481 to 0.277000. The gain channels are therefore
not disconnected parameters accidentally passing through near-zero gates.

The custom backward includes the stationary `rho` cost derivative,
`1-G_K` implicit denominator, value and risk feedback sensitivities, and
the scalar-gain sum over batch elements. Torch supplies the complete outer
softmax and affine chains. The two layers exchange normalized physical
boundaries `expm1(c)/span`.

All 48 expected cross-sample entries of the input Jacobian are exactly zero;
the corresponding 144 finite-difference entries across all three steps are
also exactly zero. Thus batch aggregation for shared gains does not leak a
sample's input into another sample's output.

## Accuracy and conditioning on the fixed roster

| Quantity | Largest observed error or limiting value | Registered gate |
|---|---:|---:|
| Full-network derivative normalized error | 1.955592730e-8 | 2e-6 |
| Full-network derivative relative error above the reference floor | 1.318773883e-7 | 2e-4 |
| Independent block threshold absolute error | 2.136963179e-15 | 1e-10 |
| Independent block value/cost/risk/message normalized error | 1.773692072e-13 | 3e-8 |
| Independent block derivative normalized error | 1.222704906e-13 | 2e-8 |
| Independent block derivative gated relative error | 2.533708289e-13 | 2e-6 |
| Feedback equation normalized residual | 1.541824242e-14 | 1e-10 |
| Largest sufficient local gain budget q | 0.350017073277442 | 0.4 plus declared numerical tolerance |
| Largest actual absolute feedback slope | 0.05903212280980217 | Each point's sufficient q bound |
| Smallest actual implicit denominator | 0.9409678771901978 | Each point's `1-q` lower bound |

The 1,102 unique recorded solves comprise 1,086 true-feedback solves and
16 disabled-feedback control solves. Exact repeated argument tuples can
reuse cached solves. The audit checks all nine declared invariant fields
per recorded solve; cache reuse does not change the forward map or backward
formula. All recorded unexpected failed-solve lists are empty.

Near-zero outputs retain a material relative-precision limitation. For the
long cell at its centering input, the message is approximately
`3.812035461e-14`, while the independent reference is
`2.387143190e-15`. Their absolute difference is only `3.573321142e-14`, but
the relative error is **14.9690 times**. The reference is below the
predeclared 1e-7 extra relative gate floor; the normalized gate passes.
The threshold has the corresponding large near-zero relative error.
These rows are preserved. A finite qualification pass is not a uniform
relative-accuracy claim at zero.

## Negative controls and unsupported operations

Omitting the implicit denominator produces a maximum normalized network
derivative discrepancy of **0.01279447**, above the required 1e-4. Its
independent block derivative discrepancy reaches **0.05852120** relative,
above 1e-3. These separations show that the registered derivative checks
would detect the missing denominator.

The run reports identical forwards for this backward-only negative control;
the reviewed source indeed uses the same forward and changes only its saved
backward derivatives. Its raw wrong-forward output was not separately
stored, so this particular byte-equality flag is not independently rebuilt
from two raw output arrays in the saved-evidence audit. The wrong Jacobian
and its finite-difference reference are stored and are fully recomputed.

Disabling both feedback terms at fixed affine parameters, gains and initial
biases changes the network output by **0.42683450** normalized, above 1e-4.
Both raw output arrays are saved, and the audit reconstructs this difference.

The eight expected refusals cover float32, non-CPU meta tensors, nonfinite
inputs, negative gains, over-budget gains, observation at the boundary of
the declared active window, a saturated sigmoid argument and double
backward. The last operation raises a RuntimeError instead of supplying a
silently incorrect second derivative. Higher-order autograd remains
unsupported.

## What this closes and what it does not

This closes a concrete integration gap: the same-generator HX value/risk
feedback, optimized cost-to-boundary map, interlayer continuous boundary
message, and learnable dual-channel gains now form a small working
first-order BP graph. The result is more than a standalone scalar formula
or a frozen-head readout comparison.

The graph stays on the active side: each observation is fixed strictly
above its threshold window. It does not cross the raw risk channel's state
kink or the global no-intervention phase. Financial parameters, physical
reset/delay and observation states are fixed, and there is no
time-dependent coupled population trajectory. A separate global-phase
coordinate needs its own implementation and numerical evidence.

The implementation is a Python/SciPy scalar root solver with reference
pricing, wrapped in a CPU Torch first-order interface. The derivative is
analytic; the network forward still solves implicit roots numerically.
No GPU efficiency, Transformer/SNN training advantage, dataset accuracy,
physical-parameter learning or full multimodal training follows from this
qualification.

## Cost and evidence identity

The first qualification takes **14.017121597 seconds wall** including its
declared setup/import work. It records Torch 2.15.0+cpu, one Torch thread,
NumPy 2.3.5, SciPy 1.17.0 and mpmath 1.3.0. The independent audit takes
0.041842462 seconds internally, 0.080527508 seconds including its subprocess.
These are qualification and audit costs, not training-speed measurements.

| Artifact | SHA-256 |
|---|---|
| result_v1.json | fbf6711754915e9b4a57d28d79c285794ddf56da288b384451344f08de8c52df |
| SOURCE_MANIFEST.json | 1d5dd49199c1b93991588e8e94730c90573805add08ba5d28c3132e5e43bc18c |
| Independent pre-execution review | f024e2d6ac38d7737bc4b545692daaee5b736d9c1028cdd674c38a2ca5e09ae3 |
| audit_hx_boundary_network_evidence.py | ec6188f9351e2e470bcd901fd8354a53424559c109e49338f232ac7f85164e5a |
| hx_boundary_network_independent_audit.json | 9859a70f4a1ab40526f56be90cb4d261511fc1311dbc75ba3ecb80e23b145bea |
| First audit-run receipt | fb73c0021dc03c6580fabfa2e5d244c05e889c99f826dc904216f529da906ac6 |

The candidate, oracle, protocol, roster, manifest and first result were not
modified during this review. This report is an addendum to the earlier
audit summary and leaves its original source manifest unchanged.
