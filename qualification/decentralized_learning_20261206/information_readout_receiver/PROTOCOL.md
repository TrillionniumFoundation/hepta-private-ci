# Receiver-only information and fixed-basis readout diagnostic

## Scope and order of evidence

This study asks where useful task information can still be decoded in the
existing, unchanged HCSN message experiment.  It is a simulation diagnostic,
not a new graph, a native distributed run, a language model, authorized user
training, or proof of useful work.  Source parameters, physical evolution,
message payloads, three communication policies, and generating laws are fixed.
Only bounded terminal readout functions are fitted.

Before any qualification forward, publish this protocol, all four Python
modules, and PARENT.json.  Verify their remote Git identities.  Execute the
qualification phase once and retain all results, including failures.  Publish
the complete successful qualification before fitting.  Publish every decoder
candidate and selection before a separate process may generate fresh examples.
No old fresh dataset is read, no failed attempt is replaced in place, and no
guard is relaxed after observing its result.  A source correction requires a
new publication and new attempt identity.

The original source is event-message commit
4283be78bd4fc7171e48eb23d8f9ad8111f70388.  The cached parents are the six templates
65201,65203,65209,65311,65317,65323, each with exactly `frozen` and
`program16_11` from fit publication 5b6aec2971b1a75e3132296e32867f23453e79c4.
Verify the full original candidate-manifest hash and all twelve used file
hashes.  This study does not claim to revalidate unused parent candidates.
All seven upstream Python source identities are checked before execution.
The inherited parent cost remains recorded in PARENT.json, including its 102
backward calls and 65.127324447-second outer process.  A new fixed-feature solve
does not establish a full-system training speedup over backpropagation.

## Frozen physical matrix and matched task laws

Use all 6 templates x 2 families x 3 policies x 2 laws = **72 physical cases**.
Policies are the already-defined `dense`, `periodic8`, and `rise1`, without new
selection or changed timing.  Precision is the original FP32 message path only.
The two laws are the original `wide` and `late`, each with its own independent
training, validation, and matched fresh examples.  There is no new OOD claim.
Queries remain exactly balanced and shuffled.  Targets are the same FP32 source
values converted to FP64 by the frozen original generator.

Each seed list below uses suffixes 201,203,209,311,317,323 in template order:

| Role | Rows per template/law | Wide seeds | Late seeds |
|---|---:|---|---|
| Qualification only | 32 | 407201,407203,407209,407311,407317,407323 | 408201,408203,408209,408311,408317,408323 |
| Training | 1024 | 417201,417203,417209,417311,417317,417323 | 447201,447203,447209,447311,447317,447323 |
| Validation | 256 | 427201,427203,427209,427311,427317,427323 | 457201,457203,457209,457311,457317,457323 |
| Fresh matched holdout | 1024 | 437201,437203,437209,437311,437317,437323 | 467201,467203,467209,467311,467317,467323 |

There are 384 unique qualification task episodes, 12,288 unique training
episodes, 3,072 unique validation episodes, and 12,288 unique fresh episodes.
Each is reused across the two families and three policies.  These reused views
are paired observations, not six times as many independent task samples.
Six template seeds are the replication units for template-level comparisons.

## V0 receiver contract and an executable exactness guard

One run of the unchanged `message_policy.simulate` produces all views.  A proxy
delegates `initial` and `step32` to the exact original model.  It records the
sink's actual post-tanh FP32 drive and state after each step.  It also computes
the pre-step source summaries, then filters them by the simulator's actual
receipt mask.  Unreceived slots are replaced by positive zero before any V0
record is exposed.  No recurrence, weight, marker gate, or update order is
rewritten by the instrumentation.

The separate receiver module accepts exactly three array fields:

- `payload32`: shape N x 40 x 2 x 3, original delivered FP32 packet bits;
- `received`: shape N x 40 x 2, the actual receipt mask;
- `local_query32`: shape N x 40, the sink's existing local query channel.

Time and source port are fixed array axes.  Port order is A then B.  It rejects
extra fields, nonfinite values, wrong shapes/dtypes, nonzero unreceived slots,
and a query timeline outside the frozen local contract.  It does not accept a
target, source value, marker, onset, pulse width, event-kind flag, future source
state, task seed, or episode ID.  The complete 8-cell state exists only inside
the original simulator and an audit-only canonical comparison; it cannot be a
decoder feature.  The receiver replay signature accepts no reference state or
label.  Static parent parameters and public model tables are fixed inputs,
verified against their manifests, not samples carrying hidden target data.

The actual receipt mask is communication timing information.  It is not free in
an entropy or wire-budget argument.  This simulation reports original logical
payload bytes (12 times packet count), record storage bytes, and compute costs
separately.  It does not measure serialized headers, clocks, authentication,
transport latency, retries, or WAN traffic.

`replay_transcript` reconstructs the sink from only V0, its initial state, its
local query, and the static receiver profile.  It keeps the original full array
shapes and the original 24-coordinate recurrent dot product, while requiring
all unused input and cross-cell coefficients to be zero.  Unknown cells never
enter that sink dot product.  It must reproduce the actual drive, all 40 sink
states, final 28-coordinate state, and final 3-coordinate projection with
identical dtype, shape, and bytes.  A second replay driven by the recorded
post-tanh scalar must reproduce the same states and projection.

Qualification runs all 72 cases on the specified 32-row sets.  Each also runs
the uninstrumented original simulator independently and compares its complete
final state, projection, send mask, and packet counts bitwise.  Three focused
boundary checks reject extra source metadata, a nonzero unreceived payload,
and a direct source-value-to-sink coefficient.  Zero head fits are permitted.
Every later train, validation, and fresh physical trace repeats the T-only and
U-only exactness checks.  Any failure saves original receiver/local arrays,
available mismatching replay arrays, and the error, then prevents further fit
or fresh inference in that attempt.  No tolerance fallback is allowed.

Padding and zero masks do not prove cross-platform bitwise reproducibility.
The claim is limited to the pinned concrete model and actually recorded
Python/NumPy/SciPy/BLAS/thread environment.  An arbitrary model object could
have extra state; this study authenticates the exact model source.  The check
is required even though static review found no receiver-information bypass.

## Four views from each same causal run

| View | Width | Information exposed to its readout |
|---|---:|---|
| Z | 3 | The original final sink projection |
| H | 28 | The original final sink probability state |
| U | 40 | Actual applied scalar sink drive at every step, after the original reduction and tanh |
| T | 320 | 240 received payload coordinates on the fixed time/port grid plus 80 receipt bits |

All four readouts receive the same local final query as a two-branch gate.
The task contract makes its entire local query history a function of that gate.
T's numeric features come only from validated V0.  H, U, and Z are read from
their recorded local arrays.  U is not a separately regrouped external sum:
FP32 addition order can matter.  Task-private values/onsets/widths are stored in
separate raw data artifacts for audit and analysis strata only.  They are never
accepted by the readout design function.

## Predeclared decoder capacity and solver

For each physical case and view, compute a query-conditional center and scale
once from its 1024 training rows, using FP32 mean/std and a minimum scale 1e-6.
Freeze these same arrays for both bases, all lambda candidates, validation, and
fresh evaluation.  No validation or fresh feature normalizer is fitted.

Two bases are evaluated independently:

1. `affine`: standardized raw view plus an intercept, separately for A and B.
2. `affine_rff64`: the same standardized raw view plus 64 fixed random Fourier
   coordinates and an intercept, separately for A and B.  For raw width d, the
   public RNG seed is 510001+d; projection entries are Normal(0,1/sqrt(d)) and
   phases uniform [0,2*pi).  The extra feature is sqrt(2/64)*cos(zP+phase).
   One bandwidth is frozen.  The projection and cosine use FP64 then cast to
   FP32; the standardized raw features and actual deployed design are FP32.
   Projection/phase arrays are sealed once for each view and basis.

The total fitted coefficients, including both intercepts, are respectively
Z: 8/136, H: 58/186, U: 82/210, T: 642/770.  This is an explicitly unequal
capacity comparison, not evidence of equal compute or equal statistical
complexity.  The 512 training rows per branch exceed even the largest 385-column
design, but this count alone does not imply full rank or statistical accuracy.
Ridge, not an unsupported identifiability claim, defines the solution.
Report actual centered singular-value numerical rank for every
view/basis/branch.  The H simplex relation is only approximate under FP32;
do not assert exact rank 27 from the physical interpretation alone.

Fit three lambda values in the fixed order 1e-6,0.01,1.0.  Each branch minimizes
mean squared training error plus lambda times squared slope norm; its intercept
is unpenalized.  Center the FP32 design and targets in FP64, compute one thin
SVD per query branch, then reuse it to solve all three lambda candidates.
Save every FP64 solution and deployed FP32 coefficient array, all train and
validation predictions, stationarity residuals, and numerical ranks.  Reject
nonfinite solutions or relative normal-equation residual above 1e-7.  Actual
predictions are a FP32 design dot a FP32 head with the declared query gate.

For each view and basis separately, select the first strictly smallest combined
validation MSE among the three lambdas.  There is no new policy, family, view,
or basis selection.  All 576 selected view/basis heads are evaluated on fresh
data.  All 1,728 lambda candidates remain in the fit archive even if poor.
No hidden-weight change, BP call, nonlinear feature training, or teacher call
occurs.  This bounded nonlinear basis can succeed or fail; its failure is not
a lower bound on all nonlinear decoders.

## Counts, costs, and output discipline

Qualification: 72 original instrumented forwards + 72 canonical forwards +
72 T replays + 72 U replays, each with 32 episodes.  The proxy's additional
message projection is included in its measured cost.  Each replay executes the
original padded 8-cell step implementation; its cost is not treated as free.

Development: 144 instrumented forwards and 92,160 episode forwards.  The same
144 physical runs supply all eight view/basis combinations.  Another 144 T and
144 U replays each process 92,160 episodes for the guards.  There are 576 basis
grids, 1,152 query-branch SVD decompositions and 1,728 complete two-branch lambda
heads, plus 3,456 train/validation prediction vectors.  Reused decomposition
cost is reported once; all three candidate synthesis/prediction costs are in
the recorded total.  Do not multiply the shared SVD by three, or omit lambda
candidates from the compute accounting.

Fresh: 72 instrumented forwards and 73,728 episode forwards, with matching T
and U replays; 576 fixed head prediction vectors, zero SVDs and zero fits.
Every physical trace, normalizer, head, raw task set, prediction, selection,
guard result and source identity is saved with a SHA256 closure.  Intermediate
40-step states have per-step hashes, with complete receiver records sufficient
for replay.  Mismatching state arrays are additionally retained on failure.

Use Python 3.12, NumPy 2.3.5, SciPy 1.17.0, and one BLAS/OpenMP thread.  Record
the Python patch version and full NumPy build configuration.  A runtime version
mismatch fails before generating data.  Record complete outer wall/user/system time,
imports, raw stdout/stderr, peak RSS, library/platform versions, inner shared
forward/replay costs, solver costs, prediction costs, and file sizes.  Nested
timers must not be summed as independent outer time.  Sources and data are
immutable per attempt.  Private desktop storage is used because the cloud
workspace is nearly full; no shared Rust lock or source is touched.

## Falsifiable comparisons and limits

Report all 576 fresh rows, including A/B/combined MSE and the zero-prediction
reference computed on those exact same targets.  No row or seed is removed for
low quality, near-zero feature variance, failed retention, or a missed late
packet.  Report each paired template and aggregate template means, not only a
favourable best view.  Primary descriptive pairs are H-affine versus Z-affine,
U-affine versus H-affine, T-affine versus U-affine, and nonlinear versus affine
within each view.  This compares actual fitted functions, not population Bayes
risks or optimally fitted function classes.  Different feature dimensions,
regularization, estimation error and capacity can affect these differences.

A narrow absolute-quality gate is A and B MSE <=0.05 for every one of the six
templates in a fixed family/policy/law/view/basis cell.  Report it separately
from any relative improvement and from the exact receiver-replay gate.  A
nonlinear or earlier-view improvement can demonstrate recoverable signal for
that bounded decoder and generating law.  A failure, including dense failure,
cannot prove that its inputs contain insufficient information.  No significance
claim is based merely on the many examples sharing six templates.

The independently proved cutoff bounds remain conditional population bounds:
periodic8 wide at least sigma_w^2/9 and late at least sigma_late^2/2 under the
specified independence and no-bypass assumptions.  They are not exact finite
sample thresholds and are not inferred from a failed head.  The diagnostic
does not supply missing packets, hidden event metadata, or the target itself.
