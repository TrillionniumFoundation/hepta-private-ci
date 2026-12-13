# Explicit query-interaction diagnostic after the primary experiment

Written 2026-12-05 after the primary results showed little effect from query
permutation in HCSN. This supplementary architecture diagnostic is motivated
by that observation. It is not an original-primary arm, fresh blind test or
proof that HCSN learned a general routing mechanism.

## Hypothesis

The fixed hidden features may contain information about the messages while a
single affine readout cannot choose between them using the late query. Adding
an explicit query-by-feature interaction tests this representational bottleneck.
The query is already present in the original input. This intervention gives
the output a direct skip connection and multiplicative structure specified
from the task, rather than requiring the hidden recurrence to discover it.

Use the original **frozen HCSN** and **frozen tanh** hidden initializations for
all three primary seeds. Keep every hidden parameter and the original fixed
feature scales unchanged. For each architecture fit three readouts:

1. `linear`: f, then an intercept; 25 fitted scalars.
2. `query_linear`: f and q, then an intercept; 26 fitted scalars.
3. `query_interaction`: f, q*f and q, then an intercept; 50 fitted scalars.

Here f has 24 final hidden features and q is the original binary query from
input step 30. In case 3, the two query values induce two separate affine
heads. This is an explicit architecture expansion; parameter/state counts
must accompany any performance comparison. The scalar query term controls
for a pure query-dependent offset without feature interaction.

For every readout choose lambda from [0,1e-5,1e-3,.01,1] using training fits
and validation MSE only, with the earliest lambda on ties. The objective is
sum squared error plus lambda times the squared coefficients on f and q*f;
constant and query-dependent intercepts are unpenalized. Use augmented
least squares, recording the complete selection grid and numerical rank.
No backpropagation, extra labels, rescaling, synthetic teacher or hidden edit
is used. Task-specific symbolic structure is additional architectural knowledge.

## Evidence protocol

Pin the completed primary source seal, original checkpoint arrays and all data
hashes. Fit all 18 candidates (3 seeds x 2 architectures x 3 readouts), save
their coefficients and source/protocol hashes, then write one candidate seal
before any supplementary test-feature extraction. Evaluate in a separate
phase with an exclusive test-access marker. The original test population is
already exposed; it is reused transparently and is not counted as new samples.

Extract test hidden features once per seed and architecture, then evaluate each
sealed affine head exactly once. This cached execution is the explicit composed
model (original hidden recurrence followed by the declared readout transform).
Save predictions and MSE for all candidates. Compare with previously saved
primary results only as retrospective context, without another tuning attempt.

Count training/validation feature extraction, head fitting, selection arithmetic,
test-feature extraction, prediction arithmetic, serialization and whole phase
wall times. Timers start after imports. Run NumPy/SciPy float64 with one numerical
thread from the launch environment. Keep every result, including absent gains.

Success would identify a useful task-specific readout design and a possible
routing bottleneck. It would not show that random features solve arbitrary
reasoning tasks, that the original HCSN learns routing autonomously, or that
explicit weight construction replaces general representation learning.
