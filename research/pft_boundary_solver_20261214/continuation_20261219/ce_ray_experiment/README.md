# Frozen cache CE-ray experiment

This runner evaluates two preregistered directions using the original TRAIN cache
and the previously exposed CALIBRATION cache. It does not read a FINAL file,
execute the language model, or deploy a candidate. The synthetic tests validate
runner behavior; they are not evidence of quality on the real training cache.

The original RAM working tree was lost before the per-example NLL repair could
be applied. These files are a reconstructed version with a new protocol ID and
new source hashes. Historical tests and hashes do not validate this version.

## Fixed experiment

The TRAIN cache has 2048 rows, 128 frozen features, and 846 writable vocabulary
columns. Its remaining 49458 logits are represented by their unchanged
log-sum-exp, so every CE evaluation still has the complete 50304-class
denominator. Training labels are full vocabulary IDs. All selected target
logits must agree exactly with their saved parent target logits.

The regularizer uses the original 256 protected training rows P:

    lambda = 1e-6 * trace(H.T @ H / 2048) / 128
    Q = lambda * I + 16 * P.T @ P / 256

The two directions are fixed before any new real-cache execution:

1. The existing selected N_rho1e-06_beta16 direction, admitted by its exact SHA.
2. A fresh Q-preconditioned gradient proposal D_Q = -solve(Q, g0), where g0 is
   independently reconstructed from the parent training logits and checked
   against the cached gradient. This is not a Newton direction.

The new direction requires no old Newton training process to construct. Its
construction time is reported separately, and both proposals are reported
without selecting a winner from calibration.

The ideal preservation interval uses all 128 protection calibration rows and
all 50304 vocabulary classes, with fixed epsilon=0 and tau=1e-8. The interval is
a binary64 diagnostic and does not certify rounding error. Each proposal has
its own interval. Infeasibility is preserved without changing any budget.

On each feasible interval, the new CE-ray solver uses the true regularized
training CE, with alpha=0, alpha=1, and the constrained minimizer all reported.
The latter two are distinct points even when alpha=1 is infeasible. Partition
counts 1, 2, 4, and 8 exercise global normalization, including empty local
protection shards.

## Parent oracle and two different gaps

Before either proposal is evaluated, every saved parent NLL is reconstructed.
The maximum absolute per-example error must be at most 1e-10. A pair of opposite
errors cannot pass by cancelling in the mean. The saved full writable-head
gradient uses the original Frobenius error threshold
1e-10 * max(1, norm(cached_gradient)); elementwise-small errors may not
accumulate beyond that threshold. The ray directional derivative is checked
separately.

The ray gap concerns only alpha on the supplied interval. A zero endpoint
ray gap does not establish optimality among all writable head updates.

At each reported point, including the optional F32 artifact, the runner
recomputes the complete-vocabulary CE gradient G in the 128 by 846 writable-head
parameter space and reports

    0.5 * trace(G.T @ solve(Q, G)).

This is the zero-multiplier upper bound against the unconstrained minimum in
that writable parameter space. All other vocabulary columns remain fixed.
It applies at every point, including an infeasible alpha=1. At a feasible point,
the same quantity also bounds suboptimality relative to a preservation
constrained minimum, but the runner does not claim to have solved that larger
constrained problem. Numerical output has no outward rounding enclosure.

## Full-vocabulary panels and F32 artifact

Both calibration panels retain their complete logits. The runner measures
parent top-1 changes, parent-winner margins, both KL directions, maximum logit
changes, and the largest possible target NLL change. No calibration labels are
loaded, so it reports neither label-conditioned calibration NLL nor accuracy.
Both panels have been exposed previously; results are not new holdout gains.

With the optional SHA-pinned parent checkpoint, the runner reads its F16
embed_out.weight rows for the writable classes and lifts them exactly to F32.
This matches the original runtime, which constructs an F32 model before
load_state_dict. Finite F16 values, including subnormals and signed zero, are
exactly representable in F32. Byte offsets use the declared storage width.
The reader also supports F32 synthetic fixtures. It reproduces the original
writer arithmetic:

    candidate_rows = (parent_rows.astype(float64) + ideal_delta.T).astype(float32)
    effective_delta = (candidate_rows.astype(float64) - parent_rows.astype(float64)).T

The artifact stores the resulting rows and effective delta, then the saved NPZ
is read back and compared byte for byte, including shape and dtype. Metrics are
reevaluated on the cached features using that effective delta. This verifies
an offline parameter artifact, not an actual model installation or a fresh
forward. It provides no uniform-alpha rounding bound or complete forward
guarantee. A previous candidate's error budget is not reused.

Input files and every path component must be regular, with no symlink traversal.
The original model path is known to be a symlink in the remote workspace;
resolve it outside the runner and verify the regular target has the pinned SHA.
Do not relax this admission rule.

## Dependencies and minimal remote command

Python 3.10 or newer and NumPy are sufficient. The actual interpreter and NumPy
versions are recorded; there is no unrelated version lock. Place the following
sibling modules alongside this directory:

- ce_ray/ce_ray.py
- ce_ray/curvature_gap.py
- field_spd/preservation_interval.py

Freeze the source snapshot and hashes before launching the interpreter. Use
-B, a clean deployment directory, and no old pycache. Runner source checks occur
after imports and therefore supplement the external launch-time freeze.

    OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 \
      /usr/bin/python3.14 -B \
      /home/qian-qi/HeptaRuntimeTasks/pft-ce-ray-53fa14228509-20261219/bundle_v3_f16/ce_ray_experiment/run_cache_ray.py \
      --training-cache /home/qian-qi/HeptaRuntimeTasks/pft66c-natural14m-scientific-fit-v1/fit/TRAINING_OBSERVATIONS.npz \
      --calibration-cache /home/qian-qi/HeptaRuntimeTasks/pft66c-natural14m-scientific-fit-v1/fit/CALIBRATION_OBSERVATIONS.npz \
      --direction /home/qian-qi/HeptaRuntimeTasks/pft66c-natural14m-newton-v2-qualification-20261218/training_v2_01/N_rho1e-06_beta16.npz \
      --out /home/qian-qi/HeptaRuntimeTasks/pft-ce-ray-53fa14228509-20261219/run_v3_001

Add --parent-model with the verified absolute regular target path to enable
the optional F32 artifact. The output directory must not exist. Admission
checks the three exact NPZ SHA values and byte counts in PROTOCOL.json and,
when supplied, the parent model SHA. Pickle loading is disabled. No CLI
override permits different caches, final data, directions, or hyperparameters.

STARTED.json records the source identity before cache admission.
FAILED.json preserves exceptions and elapsed wall/CPU time.
RESULT.json and candidate artifacts are produced only as documented by the
runner; infeasible intervals remain explicit failed proposals.

## Costs and validation

Timings include array/schema checks, direction construction where applicable,
preservation calculation, repeated partition solves, full-vocabulary panels,
and artifact readback. The total excludes the old selected direction's
training cost and original cache acquisition, which are not zero-cost steps.

Reported input bytes are the admitted file sizes, and loaded array bytes are
the initial materialized NumPy inputs, not a peak memory or disk I/O estimate.
Per-cell message estimates count the actual current six floating values plus
two integer counts per solver evaluation. They exclude transport and ingress.
All owner partitions execute sequentially in one process. This is not a
network benchmark or evidence of decentralized wall-time speedup.

Run the ten synthetic integration regressions from this directory:

    OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 -B -m unittest -v test_cache_ray.py

They cover an active preservation endpoint, uneven and empty owner shards,
independent full-vocabulary KL, the fresh Q proposal and the distinction
between ray and writable-head gaps, exact F64-add/F32-store behavior,
infeasibility, strict schemas, SHA rejection with failure artifacts,
F16-to-F32 exact lifting, signed zero/subnormal/extreme finite values,
safetensors shape/offset bounds, truncation and symlink rejection, and the per-example
NLL cancellation counterexample. See LOCAL_VALIDATION.json for newly executed
test results and exact source/dependency hashes.


The previous 9-test version is retained under version_history/recovered_v2.
Its F32-only disk reader was incompatible with the real F16 checkpoint;
this integration defect was corrected before any real-cache execution.
