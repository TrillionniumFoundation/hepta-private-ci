# Fixed response-objective alignment, with strong ordinary single-state control

The fresh dual-response failure is sealed at 93455577; its ordinary affine
reduction is sealed at fd8218dc0e1d16b356d74c346685342e1404ab4c.
Here the hypothesis is specifically a mismatch between the raw-head training
objective and the deployed zero-response rule. This study changes only readout
weights. HCSN/tanh/ordinary linear states and theta=1 remain frozen.

## One fit, common fixed data, no new prior choice

All three backends use seeds 860201/860203 and the same first 64 original TRAIN
900101 and VAL 900103 episodes, times .8/1.4/2., dt .025/.0125.
The primary prior is the already chosen changed-metric C, not selected again.
Keep its original TRAIN-only feature scale and four output scales unchanged.
No new centering, scaling, time feature, bias, or hyperparameter is fitted.

Features contain 24 real-minus-matched fast differences and two observed held
payload values. The head has exactly 26x4=104 coefficients, no intercept.
The baseline is the first 26 rows of the existing C head, which are exactly its
active response coefficients. The aligned candidate uses one SVD least-squares
fit, minimizing the actual deployed response objective

    mean ||Z W - Y||^2 + 1e-4 trace(W^T M_26 W)/4
      + 10 mean ||(Z_coarse-Z_fine) W||^2,

where Z=delta_feature/old_scale, Y=target/old_output_scale, and M_26 is the
principal 26x26 block of the original fixed TRAIN covariance metric.
This preserves the previous prior restricted to the same response subspace;
it does not silently refit a new covariance or change regularization.
Use a Cholesky factor of M_26 to form augmented rows, and SVD least squares.
Record condition number, stationarity and objective decrease against the same
baseline coefficients. There are six new joint fits, no candidate search.
One common VAL evaluation is descriptive, not a selection or fallback rule.

The response head maps exact zero response to exact zero. This follows from
no intercept, not from heldout target centering. The target-null premise remains
specific to the two declared physical worlds. Separate immutable slow-memory
ownership and before/after memory reads must remain unchanged after publishing
the actual new heads; this is not a general optimizer stability certificate.

## True state and computation costs

HCSN/tanh use real and matched-marker zero-payload trajectories. For TRAIN/VAL,
verified original real features are cached and reused; each reference is newly
encoded. Ordinary linear uses the already proven exact single response state.
Thus training has 12 new encoders and 8 reused real feature batches. Record both,
retain prior cache-generation cost, and time each fit, encoding and serialization.
All backends receive the same data and one optimizer solve, not equal runtime.
Inference uses two fast states for nonlinear backends, one for ordinary linear.
The existing zero eligibility arithmetic remains charged in all implementations.

Before new inputs exist, seal the complete source and all candidate/baseline
heads. A separate cold process generates normal 900149 and paired extra-write
900151, 128 episodes, same declared insertion rule at bin 35+{-1,0,1}.
Query .8/1.05/1.4/1.75/2./2.35 seconds, two internal meshes. Seen .8/1.4/2.;
new interpolation 1.05/1.75; new extrapolation 2.35. Same world equations are
new instances/time shifts, not new task families. Check independent RK4 targets
on sixteen episodes within 1e-8 and pre-event .8 feature/output causality.

For each backend/seed/regime execute its actual feature mechanism twice,
reverse backend order on the second pass, and require bitwise feature replay.
This is 20 unique and 40 actual checkpoint encoders; report all compute and
two descriptive timing totals without a confidence interval. Heads share features
but each actual head multiply is charged; all caches and state sizes are explicit.

## Frozen falsification rules

Compare aligned with the immediately preceding frozen response head; do not
retroactively change the previous raw-versus-response study's result.
Require >=10% mean NMSE improvement in each world and event regime, no
mean-over-seeds time/dt/coordinate MSE >1.05 of that baseline, and every
individual-seed mesh NMSE <=1e-4. Report worst individual regressions too.
HCSN-specific utility additionally requires >=10% mean advantage, pointwise
<=1.05 of both aligned ordinary controls, and no greater measured inference
encoding cost than either. Do not hide failures behind average improvement.
Check training/validation/fresh results, head norms, bias and centered error.
Nothing here fills the old sixth UNKNOWN confirmation, proves contraction,
trains recurrent state, or demonstrates recursive self-improvement.
