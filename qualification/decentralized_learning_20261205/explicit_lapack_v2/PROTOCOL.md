# Distributed frozen-feature learning: numerical qualification

## Revision 2: explicit arithmetic correction

The first, retained run used NumPy 2.3.5 QR/solve. Independent inspection found
that NumPy promotes those factorizations internally to FP64 before casting the
returned array to FP32. Its QR32 results therefore describe FP32 stored factors
with FP64 factorization, and are not evidence of FP32 QR arithmetic. This revision
changes only the QR/Gram solver backend to checked LAPACK sgeqrf/sgesv for FP32
and dgeqrf/dgesv for FP64, preserves pre-cast coefficients for every feasible
candidate, and uses new evaluation seeds. The first run's source and evidence
remain unchanged. Training, validation, architectures, lambdas and selection
rules are unchanged. No first-run evaluation row is used for this revision's
selection. The correction is prompted by implementation review, not parameter
search; prior results were visible and this is explicitly a follow-up experiment.

QR32 has actual single-precision local and merge factorizations, followed by
the declared small FP64 SVD. It is not an entirely single-precision pipeline.

Protocol date: 2026-12-05 (America/New_York). This follow-up uses the existing
HCSN candidate at `951e6f06b6b5a0595a3714df7767426f8e71c546`; its published scores
have already been observed. They are reproduction inputs, not a new blind test.

## Question and fixed conditions

Can independent nodes merge fixed-feature learning statistics without destroying
the quality of the current FP32 Hepta neural operator? The source has 24 features,
25 affine head parameters, four architectures and three seeds. Hidden parameters
remain frozen. The network is a small synthetic memory task, not a foundation model
or a deployment with real users. Source and data hashes are checked before use.

The 128 original training rows are sorted by target and split into four equal,
non-IID simulated contributors. All contributors use one identical train-only
normalizer, feature map and output schema. Training features are recomputed through
the original FP32 recurrence and compared bitwise with the saved original arrays.
Validation has the original 64 rows. The final coordinate is an unpenalized intercept.

Every method attempts the same eight lambdas:
`0, 1e-12, 1e-10, 1e-8, 1e-6, 1e-4, 1e-2, 1`.
The objective is mean squared error plus lambda times the squared norm of the
non-intercept coefficients. The root adds `sqrt(n*lambda)` penalty rows once.
The common SVD relative cutoff is `eps64*(128+25)`. This controlled cutoff is not
a claim that FP32 factors retain all singular directions down to eps64.

Methods: centralized augmented SVD64; distributed normal equations in FP32 and
FP64; local and merged QR factors in FP32 and FP64 (both use a final small FP64
SVD); an equal-size average of four separately fitted local heads as a negative
control; and L-BFGS on the identical frozen-head objective, starting at zero with
1000 iterations maximum. L-BFGS is a gradient optimizer for the head, not full-network
BP. Its stopping status, iterations, evaluations and gradient norm are retained.
Low-precision arms round targets and arithmetic as declared; original labels are
used to score all predictions. No failed solve is silently replaced by another.

Each method is evaluated at every lambda and chooses the first finite strict
minimum of actual FP32 validation MSE. Per-lambda objectives and differences from
SVD are retained so selection cannot conceal numerical loss. Original SVD-selected
lambda comparisons are also reported. All fitted coefficients are cast to FP32
before prediction. Floating-point associativity across merge orders is checked
numerically, not asserted bitwise. Factor identity is not an assertion of unique
QR bytes across platforms.

## Frozen evaluation and costs

All 84 selected heads (12 source models times 7 methods) are written and hashed
before new data are generated. A separate evaluation process verifies the seal.
New ID seeds are `87601,87603,87609`, OOD seeds `97601,97603,97609`, each with 512
episodes. The existing generator is used unchanged; OOD multiplies a/b channels
and the target by 1.5. These are new populations of the known task, not independent
real-world domains. There is no test-based repair or re-selection in this run.

One CPU numerical thread, no GPU, no external teacher calls. Record feature replay,
statistics/merge, solver, validation, serialization, source checking and evaluation
times separately, plus process wall/CPU costs. Feature work is shared among methods
and must not be charged once to only one method. Dense and packed numeric payload
sizes are calculated; no WAN speedup is claimed. This qualification does not measure
teacher generation, real network transfer, production adoption or operator time.

## Derivation and limits

Let `Z_i=[X_i,y_i]=Q_i R_i` with orthonormal Q columns and retain every economic-QR
R row, including target residual information. For all w,
`sum_i ||X_i w-y_i||² = sum_i ||R_i [w;-1]||²`.
QR of stacked R factors therefore preserves the entire least-squares objective in
exact arithmetic, including when a shard has fewer samples than columns. This is
the established TSQR/square-root idea, applied here to Hepta source artifacts;
it is not a new mathematical algorithm. Normal equations square the condition
number; their validity in real arithmetic does not guarantee FP32 accuracy.

Source overlap and coordinate mismatch are rejected. Local source identifiers do
not authenticate consent, data truth, independent users or Sybil resistance.
Factors are not private: sufficient statistics can reveal information. Revocation
requires rebuilding from retained authorized leaves; this implementation does not
claim exact subtraction from an already compressed factor. It does not update the
encoder, discover a circuit, or solve NDU optimal control globally.

Reference: Demmel, Grigori, Hoemmen and Langou, communication-optimal QR:
https://www2.eecs.berkeley.edu/Pubs/TechRpts/2008/EECS-2008-89.html
