# GPU refit of the two native-security stages

Fix this protocol before the GPU outputs. Reuse all eight original outcome
matrices, confirmed by their existing int64 SHA-256. Four seeds, 49 train
stimuli, two exponential censor clocks, 32 and 2048 train Bernoulli outcomes
per stimulus/clock, and 193 independently scored test stimuli use the existing
deep-native-direct definition. Fit all five unknowns within the original box.
Fit routines receive only train counts, stimulus values, clock parameters, and
the public native Table I security map. No ground-truth parameters, probability
or held observations enter training.

Use float64. Tabulate the two strict native security functions on the positive
margin interval [0,1.8] at 1025 knots, interpolating cubic on this side and
using the actual recovery extension below the wall. Share identical functions
in both methods. Verify based on independent native values and derivatives,
then score every fitted parameter vector independently with the original
uninterpolated native equations. Charge transferring a per-fit batch, training,
and copying back five fitted numbers. Device synchronization brackets fits;
the inner loops use device operations and fixed iteration budgets. Common
native table and program/device initialization, common warmup, and terminal
holdout scoring are reported separately. No graph compilation is requested.

Direct fitting uses two observed count frequencies to invert terminal mass to
distance, then bisects the monotone second-price warp. In parallel, evaluate
a 15 x 21 hidden slope and threshold grid. For each hidden candidate solve the
three-variable box-constrained weighted least-squares problem by enumerating
all 27 faces and the unconstrained interior. Refine three separated starts
using seven 3x3 half-step stencils. The corrected direct method takes two
output-only Fisher pseudo-target refinements with the same search and a
train-likelihood backtracking acceptance. It takes no derivative through the
first price layer. It is not a single closed-form update.

BP differentiates the exact aggregate binomial log likelihood through both
price stages with PyTorch reverse mode. Its three simultaneous starts use
the CPU reference starts. A 24-update projected Fisher/Newton optimizer uses
the exact five-column probability Jacobian for curvature preconditioning and
device-resident backtracking. Include its analytical-Jacobian cost. A separate
six-update BP is a favorable predeclared comparison for limited fitting time.
Keep all four methods and four seeded outcomes; counterbalance fitting order
across seeds/replication regimes. A quality match is held conditional cross
entropy within 0.0001 nats/outcome of the 24-update full BP fit; also report
sampled NLL and true probability RMSE. This comparison is exploratory on the
original already-examined simulation and measures this five-parameter graph.
