# Native 241-coordinate correction with matched and native gradient controls

Keep the [compact edit replay](../reduction/edit/compact/PLAN.md) and
original 241-coordinate full ring interaction basis. Same three BP-trained
B models, A source grouping and feedback, exposed SGD test trajectories,
eight source updates, 512-row gradient batches, penalty four, clipping,
fixed signed 8-bit star codec, projection scales, threshold and source 3
withdrawal. These are corrections to a fixed base. Do not substitute
outcomes from the newer four-byte decision-only protocol. No selection
based on test or host timing. Bind source, compiler settings, prior runs
before measurement and resulting fitted states before scoring.

## Methods

* Native mixed-precision ridge. Compute the local projections by
  streaming sparse nonzero input coordinates through a C kernel. Perform
  fixed Q8 rounding at double precision and materialize the 35-byte
  remote packet per row. Read those bytes back when constructing the
  frozen 241-coordinate basis and computing its baseline probabilities.
  Form 512-row single-precision triangular products and right-hand sides,
  sum in double precision per source and across sources, then solve the
  original regularized equations in double precision after each source.
  Bound coefficient errors by the residual of the original regularized
  system and compare predictions to previously locked double precision.
* Native same-basis Adam. Independently materialize identical features,
  then update the 241-coordinate residual head with one original-order
  pass, identical objective and gradient batch schedule, float32 Adam.
* Native full BP. Use the same native nonzero-input traversal in float32
  for the full model's first projection and its weight gradient, the
  same three-level forward reduction and backward message tree, tanh
  layers, cross entropy and Adam schedule. Also rerun and verify the
  original dense full BP trajectory as a separate control. Report any
  numerical drift in the changed accumulation order.
* Original double-precision triangular solve with the existing Python
  feature path as an implementation baseline. Verify its stored states.

## Cost and deletion

For three seeds and three fresh repetitions per seed rotate the arm
order with a fixed pseudorandom permutation (seed 2412893). Measure wall
and CPU for feature generation including materialized traffic, updates
and total feedback processing including input gather and snapshots.
Do not share feature rows, predictions, packet buffers, sufficient
statistics or gradients across arms or repetitions. One-time native
build, loader, prior base fitting, input preparation and data reads are
separate. Include a cold performance discussion. Do not charge one
method's prior base fit solely to its competitor.

After each complete fit, withdraw source 3. For ridge subtract its
retained sufficient statistics and solve, then independently train the
seven survivors again from raw feature rows without using any prior
feature or statistic cache. Report these two costs and restoration
error separately. For gradient controls perform an independent clean
replay, not a warm continuation. Report the observed complete-plus-one-
withdrawal cost and a conditional break-even formula for repeated
independent withdrawals from a common untouched parent. State what
memory is retained and which costs may actually be amortized. No claim
about forgetting feedback used in base training, input design or
calibration.

## Tests and interpretation

Report half, complete and withdrawn Brier, paired dialogue bootstrap
intervals (4,000 draws), branch costs and traffic. Require primary
complete Brier at least .001 below uncorrected Q8 and within .00005 of
the original 241-coordinate double correction, maximum probability
drift below .001 from that reference on all three checkpoints, no Q8
packet mismatches, and maximum prediction difference below 1e-7 between
native deletion and the independent seven-source retraining. Compare
to both full BP implementations and the same-basis Adam without
discarding any arm. Claim a CPU speed advantage over a control only if
the complete CPU median is lower and at least seven of nine paired runs
are faster. Apply the same rule separately to complete plus one actual
withdrawal and report corresponding wall-time counts. Report all
failures. No general claim of replacing end-to-end backpropagation.
