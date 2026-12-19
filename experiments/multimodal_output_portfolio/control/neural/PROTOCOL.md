# Four-output neural mechanism experiment: protocol v1

Status: source preparation; no training has run in this subtask. The local Python
does not have PyTorch. Runtime execution must use the existing authorized
HeptaRuntime Colab/Kaggle path; this subtask does not submit cloud work.

## Scope

This is a small synthetic mechanism experiment, not a foundation model, a
replication of the historical large experiment, or a demonstration of natural
language, natural speech, photographic image, or realistic video generation.
Historical checkpoints and reports remain separate evidence. The experiment is
intended to close narrower protocol gaps: target-free online feedback, explicit
decoder/controller cost, fixed train/validation/test splits, and a genuinely
parameter-matched ordinary-gate comparison.

## Frozen design

- Four noisy input channels represent symbolic text tokens, a waveform, a small
  image and a short video. Four trainable neural encoders initialize a shared
  recurrent state. Four trainable neural heads produce token logits, waveform
  samples, image pixels and video pixels. Synthetic renderers create datasets
  only; predictions are neural network outputs.
- The core preserves the historical frozen-interval Brownian first-passage
  kernel and interval-end-reset-mean approximation. The ordinary ablation has
  the exact same trainable tensors and changes only the event/reset formula to
  a sigmoid gate. Neither is a sampled spike or a continuous renewal simulator.
- Run seeds 11, 23 and 37 with independent fixed train, validation, test and
  held-out factor-combination OOD sets. Training targets may be used for
  supervised generation and for counterfactual controller labels. Validation
  selects the best fixed schedule and feedback stopping penalty. Test and OOD
  labels are accessed only after online action traces have been frozen.
- A refinement action updates one modality's latent and decodes that head.
  A trained critic distills privileged finite-horizon oracle labels for at most
  two refinements, including STOP and dense-MAC costs. The training teacher
  enumerates every legal successor, rather than substituting one-step marginal
  gain for continuation. Its inputs are compressed latent state, current
  predictions, action counts and remaining budget. No inference
  feature contains target factors, target outputs, true errors or future labels.
- Compare no-refinement, equal round robin, validation-selected best fixed
  schedule, learned feedback continuation, and an explicitly nondeployable
  offline oracle. The oracle uses labels only in a separately identified
  evaluation path and is not a deployable baseline.
- The hard per-request budget includes all input encoders, initial core and all
  initial decoders. Each selected action charges its refiner, core and selected
  head. Feedback also pays for critic evaluations, including STOP decisions.
  Fixed schedules do not pay an unexecuted critic. The hard budget is a dense
  Linear MAC accounting budget, not a total FLOP or wall-time guarantee.
  Scalar nonlinear/special
  functions, profiler operator/kernel counts and measured time are reported
  separately from dense-layer MACs; MACs are not claimed to be total FLOPs.
- Report each modality loss, predefined joint quality, actual accounted MACs,
  model calls, action counts and synchronized latency. Report generator training
  and additional critic training time/MACs separately. Keep failures and
  negative comparisons. No hyperparameter changes after test examination.

## Immediate limitations / remaining work

1. PyTorch is absent locally, so only syntax/source checks are possible here.
2. The historical ROG checkpoints cannot be inspected by this subtask's local
   shell; runtime_audit owns that connection and must validate their relation.
3. A <=600-second run is a smoke/mechanism budget. It cannot establish general
   multimodal quality, statistically conclusive architecture superiority, or
   parity with historical checkpoints. The script enforces a wall-time limit
   and records incomplete work rather than silently claiming completion.
4. Synthetic known-factor targets are an artificial setting; the OOD split is
   only held-out factor combinations, not real-world distribution shift.

No cloud run, new checkpoint or performance claim exists until a real execution
receipt and result artifact are returned.

## Historical evidence and concrete v1 settings

The local `runtime_audit_sources/legacy_reports.json` contains real earlier R11Q
work on CREMA-D-derived learned heads, finite-state controls and portfolio risk.
This synthetic script does not supersede it or establish improvement over its
checkpoints. It addresses explicit cost accounting and target-free policy APIs.

The single file embeds the source-bound core. Width 12; three seeds; 384 train,
48 validation, 64 test and 64 OOD cases. OOD holds out the factor combination
`a=3, b=3`; all individual factor values occur during training.

Predeclared joint utility is `.55 * mean(exp(-normalized_loss)) + .45 *
product(exp(-normalized_loss))`; net utility subtracts `.01 * dense_MAC/budget`.
Validation chooses the best legal fixed path (at most two actions) and the
critic's cost-conditioning parameter from `{0, .01, .03}`. Online features do
not contain hidden generative factors, clean targets or measured true error.

The offline oracle enumerates legal terminal paths using labels. Its enumeration
cost is reported separately from its hypothetically selected path's cost. It
has free decision information and is an enlarged-class upper bound, not an
online budget-compliant deployable method.

Dense cost accounting is cross-checked against actual forward hooks for every
deployed evaluation policy. Batch time, three serial single-request timings,
CPU operator counts and CUDA device event names are separately reported.

## Interpretation audit for the frozen execution

Executable SHA-256 frozen for runtime review:
`9ba7ff07db3a3666290b8911b6668cfae8aa93f387ed11ffc2ae860af7ec7804`.
Only this explanatory document and README may change during that execution.

1. **Objective:** the controller approximates risk-neutral expected terminal
   joint utility minus a linear dense-MAC charge. Exponentiating each modality's
   normalized reconstruction error creates a bounded quality score. It does not
   implement entropic trajectory risk, recursive NDU, a BSDE/FBSDE solver or the
   classical Merton wealth process.
2. **Generator training is different:** its supervision is the arithmetic mean
   of four normalized losses at the initial state and after one/two random
   refinements. The critic teacher uses the non-additive terminal utility. This
   is not end-to-end neural generator training directly on NDU.
3. **Small synthetic support:** IID splits share the same 60 clean categorical
   factor combinations, with independently drawn corruptions. OOD is exactly
   `(3,3,c)` for `c in {0,1,2,3}`, repeated under noise/dropout. OOD sample count
   is not the number of distinct unseen semantic tasks. This is reconstruction
   and limited combination extrapolation, not open-ended language/media tasks.
4. **Conditioning:** four input encoders feed a common initial state. Later
   refiners use their own recurrent latent state; they do not re-read the inputs
   or exchange updated cross-modal latents. The controller sees four branches
   and the utility couples their qualities. A fully interacting joint field is
   not tested here.
5. **Q scope:** exact enumeration produces target-informed labels for a
   depth-two tree under the frozen generator. A small critic regresses on
   compressed observations. This does not prove exact learned Q values,
   executable-policy Bellman consistency or global optimality. See the
   privileged-label distinction below.
6. **Ablation scope:** matching trainable parameters and dense MACs does not
   match wall time. Hepta performs additional special/scalar functions. The
   ordinary branch is a sigmoid substitute in the same structure, not a broad
   optimized RNN/Transformer baseline.
7. **Timing scope:** three synchronized repetitions of the first test request
   are descriptive timings, not p95/p99 latency or a hardware benchmark. Batch
   timing and profiler events answer separate questions.
8. **Statistical scope:** all three paired training seeds share the data. Report
   paired seed differences, their mean/spread/signs. Do not treat seed-by-case
   cells as independent tasks, especially for the four OOD clean targets.

## Privileged teacher labels versus implementable continuation

At a training root, the teacher takes the maximum over second-action terminal
utilities separately for each training target, and only then regresses those
labels on the controller's observations. Under noisy partial observation,

`E[max_j U_j(target) | features] >= max_j E[U_j(target) | features]`.

The inequality can be strict: with two equally likely hidden target states and
two actions each succeeding only in its corresponding hidden state, the
target-informed maximum is always one, while a controller without informative
observations achieves at most one half. Therefore even infinite critic capacity
does not generally make this two-step teacher a Bayes-consistent deployable Q
teacher. Current features also omit the core's content/voltage/adaptation/event
state tensors, retaining only latent outputs, summaries, counts and budget.

This is **privileged oracle-label distillation**, not a test-label leak: clean
targets are used only in training-label construction, validation selection and
offline evaluation; the online policy API still receives no test target. The
frozen run tests whether that distilled policy helps empirically. A later
implementable-policy Bellman correction must be a separately versioned protocol
with a fixed observation model, rather than a retroactive relabeling of this run.
