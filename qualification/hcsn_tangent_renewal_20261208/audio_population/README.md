# Full population audio interface and prospective comparison

This stage makes the complete population model trainable through a newly
learned audio encoder. It uses the restored AudioMNIST calibration and
development arrays. It does not load a pretrained receiver, change an old
receiver experiment, or access a historical test split. At the source-freeze
stage, the gradient and numerical interface checks have been performed; the
three formal fit receipts are separate artifacts produced by the fixed runner.

## What the model actually computes

The original waveform transform produces six time bins with sixteen log-mel
bands. A new affine encoder and tanh map the normalized bands to external
forcing for six first-layer populations. This is **a fixed waveform frontend
followed by a learned encoder**, not a learned raw-PCM frontend.

Each population retains 32 active cell masses, 60 refractory age-bin masses,
and a guarded boundary coordinate. Twelve populations therefore retain 1,116
dynamic scalars per example. The simulation lasts two complete refractory
delays: 120 steps of `dt = 1.755 / 60`, for physical duration 3.51.

The flux matrix `W` is diagonal. The boundary matrix `B` has only its lower-left
six-by-six block populated. Thus the second layer receives the first layer's
physical boundary through `B b`; it does not receive the encoded features or a
hidden direct connection to the head. Its density and age state still evolve
through the complete conservative reset-and-release update.

The last layer supplies two active-mass readouts at each frame endpoint:

\[
R_{i,k}(t)=\sum_j m_{i,j}(t)
  \phi_k\!\left(b_i+(L-b_i)x_j;b_i\right),\qquad k\in\{C,h\}.
\]

The six endpoint readouts are averaged, centered and scaled by fixed continuum
stationary quantities, and passed to a learned linear ten-class head. The
scaling uses fixed physical parameters and quadrature, not label statistics.
There is no additional cell-width factor: `m` already denotes cell mass.
Refractory mass is not silently counted as active value.

`C` and `h` are the analytically validated **frozen-boundary family** from
[the dual-channel derivation](../theory/dual_channel_closed_form/README.md).
Here `h` is a discounted hitting transform, not a vanilla put payoff. For a
moving boundary these readouts do not equal the future value of the actual
nonstationary process. This implementation also does not interpret them as a
proved pair of restoring and panic forces. Regeneration in the state dynamics
comes from threshold outflow, a refractory queue, and reset injection.

## The derivative includes the moving evaluation sites

The readout derivative is

\[
\delta R_{i,k}=\sum_j \phi_k\,\delta m_{i,j}
+\sum_j m_{i,j}\left[\partial_b\phi_k+(1-x_j)\partial_y\phi_k\right]\delta b_i.
\]

Both terms enter the reverse pass. The boundary derivative is multiplied by
the guard mobility to produce the boundary-coordinate cotangent. Cotangents
from the six endpoints are inserted at their corresponding post-step states.
The reverse population pass then includes all earlier steps, refractory
release, smoothed reset-source motion, ALE velocity, implicit diffusion solves,
current-flux feedback, and both controller matrices. Repeated frame forcing is
summed back to its encoder frame before applying the tanh derivative.

The trainable parameters are:

| Group | Scalars | Parameterization |
|---|---:|---|
| Encoder weights and biases | 102 | Affine 16-to-6 map followed by tanh |
| Controller times | 12 | `1 + softplus(raw)` |
| Controller baselines | 12 | Fixed center plus `.3 tanh(raw)` |
| Self-flux gains | 12 | `.2 + .1 tanh(raw)` |
| Cross-layer boundary gains | 36 | `.3 tanh(raw)` in the allowed block |
| C/h readout head and biases | 130 | Affine 12-to-10 map |
| **Total** | **304** | All groups receive the complete discrete derivative |

`D=1`, `r=.3`, `c=1`, `L=1`, `a=.9`, `d=1.755`, the initial boundaries and the
initial stationary law remain fixed. This is necessary for the declared
derivative scope: the analytic channel module presently provides boundary,
site and mass derivatives, not a trainable-diffusion derivative. No dependence
of a trainable initial law has been omitted.

The gradient is exact for the declared numerical discretization. It is not a
claim of an exact continuous-PDE gradient. The finite scalar nonclosure result
in [the separate theorem](../theory/no_finite_closure/README.md) explains why two
instantaneous readouts cannot generally replace the density and age state.

## Executed numerical checks before fitting

[INTERFACE_VALIDATION_PROTOCOL.json](INTERFACE_VALIDATION_PROTOCOL.json) was
written before its checks. They decoded only `old_cal.x`; no labels,
development arrays, or test arrays were read. The actual results are in
[INTERFACE_VALIDATION.json](INTERFACE_VALIDATION.json).

The batch implementation was first compared against independent calls to the
original single-example implementation over 65 steps, more than two complete
delays. Forward and whole-trajectory VJP differences were below `2.8e-16`, and
the joint directional finite-difference error reached `3.93e-12`. Conservation
drift was below `2.45e-15`. These are arithmetic consistency checks, not training
or generalization evidence.

The complete encoder/population/readout/head chain passed four directional
checks: all parameters plus input, encoder alone, boundary coupling alone,
and head alone. Each used three independently declared finite-difference step
sizes. On eight unlabelled calibration inputs, refinement from `(N,M)=(32,60)`
to `(64,120)` with the same physical parameters and duration gave:

| Quantity | Observed | Preregistered maximum |
|---|---:|---:|
| Relative total-emission L2 difference | 0.00085836 | 0.02 |
| Maximum physical-boundary difference | 0.00046093 | 0.01 |
| Normalized readout-feature RMS difference | 0.00165626 | 0.02 |
| Maximum conservation drift | `9.11e-15` | `5e-10` |
| Minimum cell or age-bin mass | Positive | Nonnegative |

This local check does not establish uniform accuracy over future learned
parameters. Therefore each formal seed repeats an initial check and performs
the same predetermined final check on sixteen calibration inputs. A final
failure retains the fitted model and its scores, but marks the continuum
resolution qualification as failed. It does not trigger retuning or silent
replacement by the finer solver.

The leaky and complete Transformer reverse passes also passed whole-objective
directional checks (`4.34e-12` and `6.93e-12` best absolute errors). The LIF
forward uses hard thresholds and a triangular surrogate for training. Its
`8.55e-11` check concerns the **frozen local affine surrogate graph**; it does
not claim to differentiate the hard-threshold objective. See
[BASELINE_VALIDATION.json](BASELINE_VALIDATION.json).

## Cost and the meaning of the comparison

The NumPy implementation batches independent examples and shared parameter
cotangents without a large block-diagonal matrix. It uses batched Thomas
elimination across activity cells. This helps batches, but does not make the
large population state cheap.

On the local reference CPU, the complete forward and reverse pass with batch
32 took 1.09–1.53 CPU seconds across three measured repetitions. Its retained
array tape occupied 190,832,160 bytes, about 182 MiB. Batch 16 occupied
95,532,576 bytes. The compact baselines required much less work in the separate
single-sample cost diagnostic. These preliminary timings must not be promoted
to cloud training speed ratios, and the earlier sevenfold **batching kernel**
ratio must not be called a sevenfold encoder-training gain.

| Arm | Trainable parameters | State or representation per example | Temporal computation |
|---|---:|---|---|
| Full population | 304 | 1,116 density/age/boundary scalars | 120 conservative population steps |
| Leaky | 314 | 16 leaky state scalars | Six observed frame updates |
| Hard LIF | 314 | 16 voltage scalars plus transient spikes | 120 hard-threshold updates |
| Transformer | 274 | 24 residual token scalars plus 36 attention entries | One full attention/GELU block on six tokens |

Parameters are approximately matched; state size, operation count and
arithmetic are not. The formal comparison separately controls fitting CPU:
each arm receives the same 30-second process-CPU update budget, with no update
cap for a fast baseline. All data decoding, numerical qualification, model and
optimizer preparation, artifact writing and scoring remain in the full
workflow clocks. The common Adam configuration is fixed prospectively; it is
not a per-architecture tuning study.

## Frozen scientific runs

[TRAINING_PROTOCOL.json](TRAINING_PROTOCOL.json) specifies all three seeds,
the rotated arm order, learning rate, batching stream, source/data checks,
failure behavior and fixed final endpoints. Each seed is a separate scientific
run on the same allocated CPU runtime. No seed or device may be selected for
its observed result.

From the unpacked, hash-verified cloud bundle, invoke the following commands
as separate sequential scientific runs:

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 python -B audio_population/run_audio_comparison.py --data inputs --output run_271 --seed 271
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 python -B audio_population/run_audio_comparison.py --data inputs --output run_577 --seed 577
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 python -B audio_population/run_audio_comparison.py --data inputs --output run_911 --seed 911
```

The actual update CPU is recorded. The runner admits a further step only when
the remaining budget exceeds a margin over the largest completed step cost.
If a trial nevertheless finishes over budget, its candidate is not committed;
the trial's CPU and actual total cost are retained. Unused budget is visible.

All four candidates are sealed before development arrays are decoded. Every
candidate is scored once on old/new calibration and old/new development;
there is no development checkpoint selection. The runner preserves each
candidate, normalization, logits, labels and speaker/record identifiers for
independent recount. It also reports changes and first-update gradient norms
for every parameter group, including the encoder and cross-layer boundary
matrix.

Caught failures preserve the phase, arm, clocks, last admitted parameters and
trace. Completed prediction panels remain on disk. A process killed without a
catchable exception, or a storage device that cannot write, can prevent a final
receipt. Infrastructure-only retries must retain the failed attempt and use
the same protocol without inspecting partial quality to choose a restart.

These are small **calibration/development feasibility** results. Even a positive
outcome would not establish a full-modality scaling advantage, a held-out test
result, superiority to a tuned production Transformer, or replacement of BP by
weight-space programming.
