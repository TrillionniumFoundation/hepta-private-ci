# Rollover HCSN attribution and physical-clock qualification

Declared 2026-12-06 after inspecting parent commit
`951e6f06b6b5a0595a3714df7767426f8e71c546`. This follow-up preserves the earlier
experiments, including negative results. Small source files were recovered
after executor resets; no fitting or fresh evaluation preceded this protocol.

## Questions and fixed design

Test whether the earlier actual-FP32 fixed-feature result survives independent
hidden seeds, complete force/observation-map controls, input disturbances and
refinement of the physical clock. This does not compare trained Transformers
or establish general replacement of hidden-representation learning by BP.

Keep eight units, 26 active probability bins, refractory duration .05, five
input channels, and dt=.025 during fitting. Nine arms are frozen:

| Arm | Force | Reward/observation map |
|---|---|---|
| hcsn | original financial | original financial |
| financial_polynomial | original financial | z,z^2 |
| generic_financial | x | original financial |
| generic_polynomial | x | z,z^2 |
| affine_financial | affine approximation | original financial |
| affine_polynomial | affine approximation | z,z^2 |
| quadratic_financial | local quadratic normal form | original financial |
| quadratic_polynomial | local quadratic normal form | z,z^2 |
| tanh | original state-matched tanh recurrence | original averaging map |

Here z=x/TOP. Fit the affine force to the fixed 26-point financial force by
unweighted least squares, without task data. For the quadratic force take
i=argmin(H), c=(H[i-1]-2H[i]+H[i+1])/dx^2 and
Hq(x)=H[i]+c*(x-x[i])^2/2. Require an interior i and c>0; otherwise fail.
This normal-form control inherits the financial geometry's minimum/location/
curvature. It is not an independently tuned generic baseline. These two
controls were added before fitting after a label-free constant-drive diagnosis
revealed the x-force operates at a much lower firing rate than the original.
Record all coefficients and approximation residuals.

The observation map feeds both recurrent communication and the final head.
This factor therefore changes both uses, not only a last readout on an identical
trajectory. Every arm has 24 final features, 240 hidden input/bias/recurrent
scalars, 25 supervised head scalars and 48 train-derived normalization scalars.
Fixed geometry is counted separately. Hidden optimizer steps are zero.

Use hidden seeds 860201,860203,860209,860213,860221,860239. Every seed and arm
shares the same 128 training episodes (860301) and 64 validation episodes
(860401). Model, train, validation and evaluation PRNG streams are disjoint.
The original task shows message a at t=0 for .1 seconds, b in t=.35..50 for
.1 seconds, query at t=.75, and asks for the queried message at t=1.

## Actual FP32 fitting and sealing

Reuse the earlier train-only standardization and eight ridge values
[0,1e-12,1e-10,1e-8,1e-6,1e-4,1e-2,1]. All hidden inference, stored statistics,
normalization, stored head and head prediction are FP32. Solve each augmented
least-squares problem in FP64 on actual FP32 features; the objective is mean
squared error plus lambda times nonintercept coefficient norm squared. Select
the first minimum of actual FP32 validation MSE. No clipping, extra search,
variance floor, hidden fitting or test-score selection. Archive every solution.

Serialize all hidden arrays as well as selected heads and normalization into
the candidate file. Evaluation reads these bytes instead of regenerating random
hidden parameters. Seal source hashes, candidates, fit/data archives and fixed
geometry table hashes at all three time steps. Verify Python/NumPy/SciPy
versions and thread limits before evaluation. Fit and evaluate are separate
commands; an exclusive marker precedes all fresh data generation.

## Fresh populations and physical clock

After sealing all 54 candidates, generate seeds 860501 and 860503, 512 episodes
each. All arms and hidden seeds use these same two populations. Conditions:

1. ID: original generator.
2. Amplitude: message values and targets multiplied by 1.5.
3. Timing: first start at original tick 0..4, second at 12..24, query at 29..35;
   messages last four ticks and query persists to t=1. This changes arrival
   times and query duration jointly; it does not isolate memory delay.
4. Distractor: independent Gaussian noise of standard deviation .03 on both
   value channels at all times, preserving masks and the original latent target.
   This is a noisy-observation robustness task, not exact target identification.
5. Half step: ID segments repeated twice with dt=.0125 and four refractory bins.
6. Quarter step: ID segments repeated four times with dt=.00625 and eight bins.

For refinement keep physical horizon t=1, delay .05, fixed active geometry,
hidden weights and head. No refitting. Tanh remains 28 states per unit and
keeps its original time constants, thresholds and gains; only alpha changes.
HCSN queue storage grows to 240/272 scalars and is reported. The resolvent is
first order and not exactly partition invariant. Report output differences and
convergence ratios without imposing a false exact-invariance pass criterion.

All 648 rows and per-episode predictions are retained. Record MSE, paired error
differences, feature scales/spectrum, head norm, mass/minimum state, event count,
refractory occupancy, edge mass, drive saturation and separate costs. Six
initializations over two shared populations do not constitute 648 independent
experiments; no general-significance claim is inferred from that row count.

## Qualification, failure handling and cost

Before fitting compare all four previously existing arms to the original
FP32 backend. Independently use dense linear solves for a complete short
evolution and compare final states; rates/feedback are shared, so this is an
independent solver check, not independent derivation of the entire model.
Check the added factorial arm's exact force/reward identities. Require finite
FP32 outputs, probability mass error <=1e-4 and state minimum >=-1e-7 without
clipping/renormalization. FP64/dense checks distinguish algorithmic error.

Limit BLAS/OpenMP/NumExpr to one numerical thread. Preserve partial files and
a failure receipt if a run stops; no changed candidate may reuse a test run.
Source changes after seal reject evaluation. Report kernel phase times after
imports separately from editor reasoning, development, provisioning and
publication. The cloud router was sought first via HeptaRuntime; unsuccessful
discovery/reachability is not cloud compute. This finite NumPy study runs on
the current executor CPU and makes no GPU or training-speed-over-Transformer claim.

The companion theory derives a distinct reset/refractory QVI reference.
The weight-edit module handles exact constrained linear problems and semantic
drift inversion. RLS is BP-free fitting, not the strict no-fitting WeightCode
protocol; neither companion is silently substituted for this network family.
