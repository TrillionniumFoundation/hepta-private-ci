# Independent review of the real-audio comparison protocol and driver

**Review outcome:** the inspected prospective protocol and revised driver have
no remaining blocking discrepancy in their declared four-arm CPU-budget,
data-role, gradient, candidate-sealing or caught-failure paths. This is a
read-only source review before formal fitting, not a report that the three
scientific runs have completed or that any architecture has won.

Reviewer: the separate population-operator implementation/audit agent. The
reviewer read the protocol, model code, fitting/evaluation driver, derivative
check code and existing verification receipts; checked receipt hashes against
the actual source files; and independently recomputed parameter counts from
the model definitions. The reviewer did **not** decode any dataset arrays, run
a model, perform a fit, retune an arm, modify owner source, or run a second
budget experiment.

## 1. Reviewed source identities

| File | SHA-256 |
| --- | --- |
| `run_audio_comparison.py` | `24076866f5caa3c596984803ea4be563d92a3c83a0b422ad96430f741548244b` |
| `TRAINING_PROTOCOL.json` | `a99a43d5b3a762c795d227edb9c86aa0e5b3ca3e441ee3d3dc9f277f2a37d923` |
| `population_audio.py` | `c7a3e00f76df22bba800853a2be94a7740520a2c172dadf2ae2a125fceac2834` |
| `baselines.py` | `da6a305d2ab9f426658bbd898baf75bb58bcf3f19114a2323f6eb656d1617ac9` |
| `verify_audio_interface.py` | `b21f2eefbe19942925b36746b925acc88f1b1ec785c8ed930da76e2a7c4cb907` |
| `verify_baselines.py` | `2738bcb3ac037d6eddd77fdc8f8b8511640046a0987927910f21293d50a532cd` |
| `INTERFACE_VALIDATION_PROTOCOL.json` | `812b5df82c816b5c3052971279c4675ade9dd0308688e0c5a533c2e671d695d4` |

The owner-provided `BASELINE_VALIDATION.json` and `INTERFACE_VALIDATION.json`
source hashes match the reviewed implementation, including its frozen
finite-volume, batched finite-volume and analytic-channel dependencies. Their
existing checks were not rerun by this reviewer. `DRIVER_FAILURE_CHECK.json`
names the current driver hash and records a zero-update injected failure
without real-data decoding; it is a failure-persistence check, not a fit.

The run package still must include the completed `SOURCE_MANIFEST.json` and
all its named sources. The driver checks those identities before fitting and
again before scoring. The outer execution receipt must bind that manifest and
the protocol to the submitted immutable source package.

## 2. Three seeds, four arms and fixed ordering

The protocol fixes seeds `271,577,911`, each with the same four models and
`30.0` process CPU seconds per arm. The per-seed order is specified before any
formal fit:

| Seed | Arm order |
| --- | --- |
| 271 | population, leaky, LIF, Transformer |
| 577 | leaky, LIF, Transformer, population |
| 911 | LIF, Transformer, population, leaky |

The driver rejects a seed outside this set and an existing output directory.
It performs one seed per invocation. Completing all three seeds sequentially
on the same allocated runtime remains an execution/orchestration requirement;
this source review cannot substitute for those three actual receipts. Failed
or interrupted prescribed seeds must remain visible and must not be replaced
by a favorable seed.

Every arm gets a fresh batch generator seeded with `seed+100000`. It traverses
shuffled calibration passes, wrapping the last partial pass into the next
permutation. The initial batch stream is therefore the same across arms;
faster arms are allowed to consume more of it. No maximum-update cap appears
in the fit loop.

## 3. CPU admission and actual cost accounting

`time.process_time()` measures the update budget. Thread pools are constrained
to one thread and checked before the scientific work. Timed work includes
batch selection, full forward/reverse evaluation, diagnostics, gradient
clipping and Adam candidate construction. The algorithm admits another step
only when positive time remains and, after the first update, the remaining
time exceeds `1.2` times the maximum completed step cost.

After constructing a candidate, the driver measures its elapsed process CPU.
If it exceeds 30 seconds, that trial is discarded: the prior theta and Adam
state remain the admitted state. The record explicitly includes the trial's
CPU, completed elapsed CPU and `committed:false`. The fit reports its actual
CPU/wall time, last admitted update time, update count and examples seen; it
does not relabel an overrun or early stop as exactly 30 seconds of execution.

The following costs are outside the update budget and remain visible within
full-main time: model construction, fit setup/GC/theta/Adam allocation, input
loading, initial numerical gates, checkpoint writing, seal verification and
final scoring. Revised code separately records fit-setup, checkpoint-array
write and seal/recheck clocks. Small remaining JSON writes are accurately
described as included only in full-main time.

The full-main timer starts immediately after importing `time` and includes
subsequent imports and every reached scientific phase. Its receipt explicitly
excludes interpreter startup before that point, its own tiny serialization,
and cloud queue/transfer/packaging. This scope is appropriate for reporting
actual experiment costs, but it is not a universal service latency benchmark.

The same fixed Adam hyperparameters and global clipping rule are used for all
arms. They are deliberately untuned references; equal update CPU does not
imply equal architecture-specific tuning effort or equal optimum convergence.

## 4. Data roles and one final scoring pass

Only four exact input hashes are admitted: `old_cal.npz`, `new_cal.npz`,
`old_dev.npz`, and `new_dev.npz`. Fitting and normalization use the two
calibration panels. The normalization statistics are fixed after computing
them from the combined calibration examples and are reused for development.

Development files are cryptographically hashed before fitting, but their
arrays are decoded only **after all four candidates are sealed**. Hashing file
bytes is distinct from decoding or using their labels. Each candidate is
written to a checkpoint, its fit record is saved, and `FIT_SEAL.json` binds
their hashes together with normalization and the run manifest. Source/input
hashes and checkpoint hashes are rechecked before development decoding.

The final scoring loop evaluates each arm once on each of the four fixed
panels. It saves logits, labels, speaker indexes and record indexes. There is
no validation-loss early stopping, development-based checkpoint selection,
or additional optimizer step after scoring. The fixed first-minibatch final
loss is reconstructed from the already produced calibration logits, rather
than used for selecting a checkpoint.

No inspected driver or imported execution path opens a test panel. This is a
static finding, and the reviewer opened no test file. Formal execution must
still report the actual source/input manifest. The intended result is a
calibration/development feasibility study, not a held-out test estimate.

## 5. Parameter counts and architecture integrity

Independent counts agree with the declared values:

| Arm | Count derivation | Parameters |
| --- | --- | ---: |
| Population | encoder `102`; time/baseline/self `36`; boundary matrix `36`; head `130` | 304 |
| Leaky | encoder `136`; time `16`; cross layer `72`; head `90` | 314 |
| LIF | same parameter shapes as leaky | 314 |
| Transformer | encoder `68`; four attention matrices `64`; FFN `76`; two LayerNorm scale/bias pairs `16`; head `50` | 274 |

The Transformer contains the claimed pre-LayerNorm attention, residual path,
GELU feed-forward branch and second residual. Its fixed positional encoding
is not counted as a learned parameter. It is a tiny one-block reference and
must not be presented as a tuned large Transformer.

The population arm keeps twelve populations with all 32 activity cells,
60 refractory-age bins and one boundary coordinate per population: `1116`
state scalars per example before storing a backward tape. The six-unit first
layer receives the learned encoder input. Its physical boundary values are
the messages through the lower-left block of `B`; the second layer has no
direct encoder-to-head bypass. Final-layer active-mass `C/h` features feed the
head. This is the new complete population implementation, not the older
compact receiver renamed as a population network.

Near-matched learned parameter counts do not match state size, time steps,
memory, operations or arithmetic intensity. The protocol correctly exposes
these differences instead of inferring computational parity from counts.

## 6. Gradient and discretization qualifications

The population reverse pass includes the encoder, guarded controller,
boundary cross-coupling, activity/refractory evolution, moving reset source,
cell masses and total ALE derivative of `C/h`. Diffusion and analytic-channel
parameters are fixed; therefore omitted readout derivatives in those fixed
parameters are not silently treated as learned gradients. The initial law and
continuum channel centering are also fixed model choices.

Existing source-matched interface evidence reports successful joint and
component directional checks. Its initial two-grid discrepancy is about
`0.08584%` in total emission, `0.000461` in boundary, and `0.001656` normalized
feature RMS, with positive masses and mass drift below `1e-14`. These are
initial, selected-calibration-input checks, not uniform convergence results
over all learned weights.

For each formal seed, the driver additionally performs its own seeded
population gradient gate and initial mesh check on the specified calibration
inputs. An initial gate failure aborts before fitting. It performs the final
mesh check after fitting and scoring. A failed final numerical threshold keeps
the candidate and scores, flags inadequate resolution, and does not change
to a finer grid or retune the model based on the outcome.

The LIF model uses actual hard-threshold spikes in fitting and scoring. Its
reverse pass uses the declared full-reset triangular surrogate. The baseline
verification constructs a **separate frozen affine surrogate graph** for its
finite-difference implementation check. It explicitly does not call that check
the derivative of the discontinuous hard objective or EventProp. The inspected
reset derivative and interlayer chain agree with that surrogate graph.

Leaky and Transformer finite differences concern their actual differentiable
forward objectives. Their source-matched receipts pass the stated threshold.
Those checks do not make the LIF surrogate an exact derivative, nor establish
continuum-gradient convergence for the population discretization.

## 7. Review findings corrected before fitting

The initial driver lacked sufficient exception persistence. A fit exception
could lose the current arm's last admitted theta and measured cost; an error
during final mesh assessment could leave final scores without a consolidated
receipt. The initial clock wording also implied more separately timed
serialization phases than the code actually reported.

These findings were sent to the owner before any formal fit. The revised
reviewed source adds:

- `FitFailure` carrying last admitted theta and the complete available fit
  summary, including actual CPU/wall and trace.
- Phase/seed/arm/panel context, partial checkpoint/fit receipts, `FAILURE.json`
  and failure-path `FULL_CLOCK.json`.
- Per-panel prediction files and `SCORING_PROGRESS.json` written during
  scoring, so completed scores survive later failures.
- Explicit over-budget trial costs and noncommit status.
- Accurate setup, array-checkpoint and seal clocks, and precise full-main
  scope for remaining serialization.

The owner recorded a zero-update fault-injection check naming the reviewed
driver hash. The reviewer inspected that receipt and the code paths without
repeating the injection. A scientific failure causes a nonzero exit and is
not silently retried or replaced. Uncatchable process termination or unavailable
storage can prevent a final write; the protocol explicitly acknowledges that
practical limit and retains already written evidence where available.

## 8. Reporting limits and remaining execution requirements

The architecture consumes six fixed waveform-derived log-mel frames and
learns the subsequent encoder; it does not learn a raw-sample frontend.
The population's self-feedback lies in `(0.1,0.3)` and its interlayer topology
is a boundary DAG. This experiment therefore does not itself test the separate
strong-feedback bistable operating point from the theoretical analysis.

This review admits the specified small feasibility comparison for execution,
with the completed source manifest. It does not certify any as-yet-unobserved
accuracy, update count, cloud completion, runtime speedup, three-seed average
or numerical gate outcome. Formal reporting must show all prescribed seeds,
all four arms, all actual costs and any failures, preserve failed or
resolution-unqualified outcomes, and avoid using the batching kernel ratio as
an end-to-end training advantage.
