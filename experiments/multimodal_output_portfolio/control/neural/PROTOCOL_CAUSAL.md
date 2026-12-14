# Frozen-generator causal continuation correction: predeclared protocol v1

Status: implementation for review; no new training submitted by this agent.
Base executable remains frozen at SHA-256
`9ba7ff07db3a3666290b8911b6668cfae8aa93f387ed11ffc2ae860af7ec7804`.

## Scope and matched comparison

Reuse the six trained base generators (seeds 11/23/37, Hepta/ordinary). No
generator parameter update. The primary comparison is **causal_two_stage versus
privileged_two_stage**, with identical architectures, parameter initialization,
root-training batch indices, optimizer and number of training steps. The old
single-critic feedback policy is secondary because its capacity/training differ.

Both new deployed policies have one depth-one terminal-action critic and one
depth-two root critic, each `63 -> 24 -> 5`, hence 3,322 controller parameters.
Only the critic for the requested depth runs; each decision still costs 1,632
dense MACs. The budget remains 18,336 dense MACs, including the initial 10,368,
selected refinement/head costs and STOP critic evaluations. Nonlinear/special
operations, memory work and actual latency remain separate accounting scopes.

## Data, labels and updates fixed before new tests

- Terminal critic: synthetic training noise seed **101**, n=384; 120 AdamW steps,
  learning rate .003, batch 128. Targets are terminal action-by-action utilities
  minus costs, with no target-dependent future maximization.
- Freeze that terminal critic permanently before either root-label computation.
- Root label population: independent synthetic noise seed **707**, n=384. It
  shares the same 60 clean factor combinations with training but has independent
  corruptions and is not used to fit the terminal critic. The generator was
  previously trained using seed101; no claim of a new semantic distribution.
- Causal root labels: run the frozen terminal critic on child features, choose
  its feasible action without reading a target, then score that fixed chosen
  path with the root-training target. Charge the same critic/action/STOP costs
  that deployment incurs. No future oracle maximum.
- Privileged root labels: target-wise maximum over the feasible future actions
  as in the original teacher. Its deployment nevertheless uses the same frozen
  terminal critic, exposing the mismatch as the only intended label difference.
- Each root: same initial tensors and same 120 batches from seed707; AdamW .003.
  The terminal stage is reused experimentally. Report actual shared experiment
  training cost and full per-policy attributable cost separately: each policy
  represents 240 training steps; the paired experiment performs 360, not 480.
- Validation: seed **202**, n=48, chooses each new policy's price only from the
  existing `{0,.01,.03}`; chooses the legal fixed schedule by the same net value.
- New tests: noise seed **505**, n=64, and OOD noise seed **606**, n=64. OOD has
  only four clean combinations `(3,3,c)` with noisy repetitions. No new tuning
  or training based on these results.

## Evaluation and evidence

Compare causal_two_stage, privileged_two_stage, frozen old feedback, best fixed,
none, equal rotation and the separately labeled offline oracle. Preserve each
case's joint quality, net value, charged MACs and action trace. Verify charged
online MACs equal actual Linear forward-hook counts. Keep original baseline's
approximate training-cost scope distinct from measured execution latency.

Record new causal critic raw action scores and decisions on test inputs where
possible: remaining budget before/after critic, action cost and chosen action.
This is observational instrumentation; it must not alter decisions or feed any
labels to deployment. It can support later replay through an HIA selector.

The causal test decision rows include seed/mode/case/depth, finite raw scores
in STOP-first order, exact float32 bit patterns, remaining budget before/after
the critic, all four action MACs, selected action and remaining after action.
The HIA replay's `reserved_emit=0`: initial decoders were already charged and
each action charge contains its updated decoder. Score recording does not
change the decision; its CPU-copy overhead is included in instrumented batch
time. Separate serial timings disable recording.

Save exactly test505 case index0 for every seed/mode as JSON arrays of inputs,
network predictions and targets, with modality shapes. This fixed preview is
not selected for quality. Text output arrays are logits for synthetic symbols.

The oracle's tree-forward time and full label-scoring/selection time are separate.
Its free target information is not deployable and its total enumeration does
not satisfy an online request budget. Serial timings use three repetitions of
one request and are not p95. Profile only modestly; avoid expanding the matrix.

## Mathematical interpretation

The causal root evaluates a fixed deployable future policy and so removes the
per-target future-max clairvoyance mismatch. Finite data, compressed observations,
approximation error and policy improvement can still fail. No assertion of
optimal learned Q, broad generalization, entropic/recursive NDU, FBSDE training
or foundation-model quality follows. All negative results remain reportable.
