# Communication stride matched readout calibration

## Question and publication order

This follow-up asks whether the communication error seen when an existing head
is reused with stale cross-cell messages can be reduced by calibrating the head
at the deployment message stride. The hypothesis is informed by the parent
study's negative communication result. This is not an independent replication of
that hypothesis; the fresh seeds specified below are a new evaluation, withheld
until this study's candidates have been frozen and published.

1. Publish `run_study.py`, this protocol, and `PARENT.json` before calibration.
2. Verify the parent source and complete cached candidate closure, then run only
   the `fit` phase. Freeze every calibrated candidate and its development data,
   selection record, source identity, and execution receipt. Publish the archive
   and its `CANDIDATES.json` hash in a separate Git commit.
3. Verify that publication independently. In a new Python process invoke
   `evaluate` with the published fit commit and exact manifest hash. Fresh data
   generation occurs only after all frozen fit files and source identities pass.
4. Preserve partial or failed attempts. A failed fit cannot enter evaluation.
   Any source correction needs a new source publication and a new fit attempt.

The orchestrator must record the complete command, environment, exit status,
stdout/stderr, whole-process wall/user/system time, and peak RSS. Single-thread
environment variables are `OPENBLAS_NUM_THREADS=1`, `OMP_NUM_THREADS=1`,
`MKL_NUM_THREADS=1`, and `NUMEXPR_NUM_THREADS=1`. A syntactically valid commit
argument is a provenance record, not by itself remote-publication verification;
the orchestrator must verify the published Git tree independently.

## Exact parent and unchanged hidden parameters

The parent source commit is `4b5dc247e6e5eebe2e39fb84a876ed8f48a21012`, and the
parent fit publication is `5b6aec2971b1a75e3132296e32867f23453e79c4` in
`TrillionniumFoundation/hepta-private-ci`. `PARENT.json` pins both the source
hashes and the complete fit archive and manifest. The parent loader verifies all
seven upstream source files against their frozen SHA-256 and Git blob identities.

Reuse all 294 existing hidden parameter sets: six baselines, and 16 program,
16 random, and 16 adjoint candidates for each of six template seeds. Load the
actual cached FP32 parameter arrays. Do not regenerate a candidate from theta,
change a hidden parameter, run a hidden gradient, or run a FP64 network forward.
The cached theta value and parent artifact SHA-256 remain in each receipt.

Template seeds are `65201,65203,65209,65311,65317,65323`. Each template's exact
existing 128 training and 64 validation examples are reused. No development seed,
task, hidden topology, ridge penalty, or normalizer is selected again. The parent
`center32` and `scale32` must remain byte-identical for every candidate and stride.

## Calibration and selection

For each stride in `1,2,4,8`, independently calibrate all 294 hidden parameter
sets. The total is **1,176 head calibrations**, **2,352 FP32 network forwards**,
and **225,792 development episode forwards**. No candidate is omitted because it
was rejected by the original parent's selection. Method execution order rotates
by template and stride; this does not change candidate order within a method.

For each candidate:

- Run the verified parent `forward32` on its training and validation examples
  using that stride. This preserves the original 40-step dynamics: only the two
  incoming cross-cell messages to the sink use the held message cache. Local
  feedback and all other reduction operations remain unchanged.
- Construct both `E.design` matrices in FP32 using the original frozen FP32
  center and scale. Only after construction, cast the training design to FP64.
- Use the parent's exact augmented SVD/ridge solve (`RIDGE=1e-6`; query-specific
  three-feature slopes penalized and intercepts unpenalized). Cast the resulting
  eight FP64 head weights to FP32 before training/validation scoring.
- Save the actual FP32 features, FP32 design matrices, FP32 predictions, FP64
  solved head predictions, both head precisions, frozen normalizers, theta, and
  complete hidden parameter arrays. Development targets and inputs are saved
  once per template. Record SVD rank/singular values, solve stationarity, and
  deployed FP32 head stationarity against the FP64 normal equations.
- Record maximum mass error and minimum state for training and validation.
  The parent forward rejects nonfinite state, mass error above `1e-4`, or state
  below `-1e-7`. Full trajectory/state tensors are not stored; all final feature
  arrays and numerical invariant summaries are retained.

At each template and stride, the baseline is calibrated first. Its validation
task-B MSE sets the retention threshold `baseline_B_MSE + 0.005`. For each of the
program, random, and adjoint groups, begin selection with this baseline. Scan all
16 cached candidates in original index order, admit only candidates within that
retention threshold, and replace the current selection only for a **strictly
lower combined validation MSE**. Thus ties retain the earlier candidate and the
baseline remains eligible. Selection uses FP32 predictions. Validation task A
and task B are also recorded; neither fresh distribution participates in gating.

`FIT.json` contains 96 choices: six templates times four strides times four
groups (baseline plus three edited groups). Every one of the 1,176 calibrated
heads is saved, including rejected candidates. `selected_index=-1` denotes
baseline retention. `eligible_cached_candidates` counts the group's explicit
candidates; the baseline is also implicit in every edited-group search.

## Fresh evaluation and arms

After independent candidate publication, generate 1,024 examples for each seed:

| Distribution | Seeds in template order | Amplitude |
| --- | --- | --- |
| ID | `197201,197203,197209,197311,197317,197323` | 1.0 |
| OOD | `207201,207203,207209,207311,207317,207323` | 1.5 |

For OOD, multiply only the task A/B content input columns (0 and 2) and targets
by 1.5. Query and marker columns are unchanged. Every arm sees identical examples
for that template and distribution. Save all twelve generated input/target files.

At each stride evaluate exactly these five arms:

| Arm | Hidden parameters | Head calibration |
| --- | --- | --- |
| `stride1_frozen_head` | Cached baseline | This study's stride-1 baseline head, reused at the evaluated stride |
| `budget_frozen_head` | Cached baseline | This study's baseline head calibrated at the evaluated stride |
| `budget_program16` | Selected program candidate, or baseline | Head calibrated at the evaluated stride |
| `budget_random16` | Selected random candidate, or baseline | Head calibrated at the evaluated stride |
| `budget_adjoint16` | Selected cached adjoint candidate, or baseline | Head calibrated at the evaluated stride |

The word `frozen` in `budget_frozen_head` describes frozen hidden parameters; its
head has been recalibrated at that budget. At stride 1 the two baseline arms must
produce identical arrays. The unchanged stride-1 head at larger strides isolates
communication shift from the benefit of readout recalibration.

The total is **240 evaluation rows**: six templates times two distributions times
four strides times five arms. Each row covers 1,024 examples, giving **245,760
episode forwards**, **240 FP32 network forwards**, and **zero head fits**. Store
the actual fresh features, design, predictions, queries, and targets for each
row, plus mass/minimum-state invariants. No fresh metric changes a selected head,
candidate index, retained normalizer, or subsequent fresh dataset.

Report MSE, task-A MSE, and task-B MSE by stride/arm/distribution and each paired
template result. Template seeds, not individual episodes shared by the models,
are the six replication units. Report the mean across templates and paired
differences; do not turn 1,024 synthetic examples into 1,024 independent model
replications. Separately report the effect of matching the baseline head and the
additional effect of cached hidden candidates. A useful bandwidth tradeoff must
be evaluated against stride-1 quality as well as the stale-head control.

## Costs, invariants, and limits

The incremental fit invokes no BP/adjoint computation and generates no hidden
candidates. That does **not** make the cached candidates free: `PARENT.json` and
each execution receipt retain the parent search's 102 backward calls, 474 FP64
forwards, 324 FP32 forwards, 468 head fits, 53,184 FP64 and 19,056 FP32 episode
forwards, and six additional reference forwards over 48 episodes. The parent's
whole-process wall time was 65.12732444699941 seconds; its inner timer measured
64.7578991320006 seconds. These are nested measurements, not additive costs.
The adjoint cache inherits BP cost. Report incremental calibration separately
from parent-search-plus-calibration; comparisons based only on the extra SVD
time cannot establish a training-time advantage over BP.

Calibration receipts preserve per-candidate numerical wall/CPU time, artifact
write time, per-method total time/counts, and total process counts. Evaluation
receipts preserve per-row inference and artifact write time, counts, and outer
process cost. Archive packaging and publication are separate overhead; record
them separately if used in a cost claim. Inner timers exclude Python imports;
the outer launcher includes them. Hardware/environment differ from production.

Logical cross-cell payload per episode is `24 * ceil(40 / stride)` bytes: 960,
480, 240, or 120. This counts two edges times three FP32 scalars per message
refresh. It excludes envelopes, metadata, routing, queuing, retransmission,
serialization, consensus, signatures, and synchronization. This is a local
NumPy simulation with held messages, **not** a multi-process or WAN experiment.
No latency, throughput, adversarial tolerance, native owner provenance, or
cross-user useful-work adoption claim follows from it.

This experiment evaluates a small synthetic HCSN circuit and closed-form
readout adaptation over previously searched hidden candidates. It cannot prove
whole-model BP replacement, general foundation-model learning, autonomous
organization formation, or generalization to real external agent traces. The
original integration/authority blockers remain separate until exercised by a
real owner-verified product path.
