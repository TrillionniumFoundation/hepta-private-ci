# Frozen-refiner control v2

## Question and scope

This is a new experiment, not an extension of the failed anchored-residual-v1 gate. The original six generators, twelve selected residual adapters and twelve old two-stage controllers remain frozen. Old test seeds 810404 and 810505 are never instantiated. We ask whether useful refinement is being lost through expensive controller queries or inaccurate conditional action values. All outcomes, including failure, are retained.

The task is still the original finite synthetic four-output reconstruction problem. Initial observations are noisy; subsequent neural transitions are deterministic given the full generator state. Feedback here means acquiring useful computational state through a paid refinement, not receiving a new exogenous observation. The objective is risk-neutral terminal utility minus a fixed dense-MAC price. This experiment does not implement recursive NDU, estimate human cardinal utility, solve a nonlinear generator without backpropagation, or establish foundation-model scaling.

## Frozen inputs and methods

Base source SHA256: `9ba7ff07db3a3666290b8911b6668cfae8aa93f387ed11ffc2ae860af7ec7804`.

Residual source SHA256: `ad5069bf236ee16b103a0def0dea2654886e0de7d7d24cfa521fc1cc6d67603e`.

The original and residual manifests are respectively bound to SHA256 `520ddcf4982d881eb9daa7b4fe6543830904ceb999d02b050e004acf12536c1d` and `9dcc3b00f5b2f62b870779073c4a7a389060e6f57ede680d6d4ed795fc8a8b0a`. Their result hashes and every used checkpoint are checked before loading with `weights_only=True`. All three seeds (11, 23, 37), both cores (Hepta and ordinary), and both training arms (latest and initial_only) are retained, for twelve runs. The adapter selected at step 256 in v1 is not retrained or reselected.

Every run evaluates these methods:

| Method | Decisions | Controller dense MAC per query |
| --- | --- | ---: |
| STOP | No refinement | 0 |
| Strong fixed | One of all 21 paths, selected on new selection split | 0 |
| Old causal | Original frozen full-state two-stage critics | 2080 each |
| Text open loop | One root affine predictor for text depths 0, 1, 2 | 180 |
| All-path open loop | One root affine predictor for all 21 paths | 1260 |
| Text feedback | Root continue advantage; then independent terminal repeat advantage | 60, then 72 if continued |

Open-loop methods choose an entire path at the root. They must not be reported as two-stage feedback. All 21 paths are STOP, the four length-one paths, and the sixteen ordered length-two paths. STOP-first deterministic ties are used. All methods pay the same frozen initial 10368 MAC, action costs `[3504,3504,3600,5328]`, price `kappa=.01/18336`, and hard cap 25184. Each action cost already includes its decoder. Immediate STOP after a learned query still pays that query.

For the text feedback controller, costs are exactly 10428, 14004 or 17508 MAC for zero, one or two text refinements. Its total parameter count is 134 (61 root plus 73 terminal), excluding normalization buffers. These are dense-MAC claims, not latency or total-FLOP claims; normalization, scalar operations, special functions and memory are reported as excluded.

## Features and causal targets

At initialization all four modality latents and all four tuples of core states are equal by construction. Root features contain one latent vector and its four core-state vectors: 5 times width12 = 60 scalars. This removes exact cross-branch duplicates, not arbitrary information. It does not prove that the generator state is a sufficient statistic for the unknown clean target conditional on every original input observation.

Only text is changed before the second text-feedback decision. Terminal features contain the updated text latent and its four core states, plus the unchanged initial latent shared by the other three branches: 72 scalars. With the known depth, frozen weights and this fixed action class, these values determine the next text transition and current four decoded outputs. The adapter's other-modality context is recoverable for both latest and initial_only. This claim does not extend to a longer horizon or arbitrary mixed-modality feedback.

Let U[p] be the actual frozen generator utility after fixed path p. The open-loop predictors regress each separate `1000*(U[p]-U[STOP]-kappa*action_MAC[p])`, then take an argmax at deployment. No samplewise future maximum is used as a training target. Query cost is common to every candidate within one query and therefore cancels in its argmax; it is charged in evaluation.

The terminal feedback predictor first regresses `1000*(U[text,text]-U[text]-kappa*3504)`. Freeze it. On an independent root-training stream, it selects repeat only from its observed features. The root target is then `1000*(U[selected_future]-U[STOP]-kappa*(3504+72+3504*repeat))`. This includes the future query fee. Root query fee60 is common to root STOP and continue; it is charged to both in evaluation. True target arrays are used for supervised payoff labels and evaluation only. Deployed choices do not receive them.

## Fixed fitting and data

| Purpose | Seed | N | Distribution |
| --- | ---: | ---: | --- |
| Terminal advantage fit | 920101 | 4096 | IID |
| Root and open-loop fit | 920202 | 4096 | IID |
| Fixed path / deployment-method selection | 920303 | 1024 | IID |
| Independent development gate | 920404 | 1024 | IID |
| New sealed final test | 920505 | 1024 | IID |
| New sealed final OOD | 920606 | 1024 | OOD |

These are fresh noise streams over the original sixty IID and four OOD clean factor combinations. Repeated clean combinations do not create a larger semantic domain.

Ridge regularization is fixed at lambda=.001 in the average squared-error objective. Features use training-only population mean and standard deviation, with scale clamped below at 1e-6. The intercept is unpenalized. Targets are centered, and the solution is obtained with explicit float64 Cholesky and triangular solves. The same affine coefficients and normalization are cast to float32 for GPU inference; that actual deployed inference selects all future actions. No hyperparameter grid, extra fitting, early stopping, checkpoint search or weight tuning follows a failed gate.

Record explicit Gram and cross-product MAC, Cholesky inner-product MAC, triangular-solve MAC, scalar divisions/square roots, solver residual and synchronized wall time separately from neural forward MAC. Closed-form fitting applies only to these small affine controllers; the frozen generator and adapters were trained with backpropagation in earlier experiments.

## Comparisons, upper bounds and gates

The strong fixed path is selected by maximum mean net utility over all 21 paths on seed920303. Mean precedes maximum; STOP wins exact ties. A deployment-method selection record chooses the highest selection mean among fixed, text open loop, all-path open loop and text feedback, with fixed winning ties. This is an empirical development fallback, not a distributional or per-request safety certificate. All constituent methods are reported independently.

For each method and each core/arm group, the development gate passes only when both method-minus-STOP and method-minus-fixed have a positive three-seed mean and at least two of three positive seed differences. The three new learned methods provide twelve such group decisions. If none passes, finish with `controller_gate_failed_test_not_opened`; never instantiate seed920505 or920606. If any passes, evaluate every run and every method on both sealed final splits exactly once. No gate is allowed to delete failures or evaluate only winning groups. Gate decisions are engineering screens, not significance tests.

For every selection/gate/final request retain the full 21-path utility and modality-loss tables, affine raw scores, old-critic raw scores at all actual queries, query masks, selected paths, costs and actual policy utility. An independent audit can recompute every argmax, budget, cost and utility from the recorded losses. Stored feature arrays and controller weights also permit independent affine inference comparison, with float32 arithmetic tolerances explicitly separated from action mismatches.

Report five hindsight upper bounds: free all-path oracle; old two-query architecture oracle (one query for STOP, two for every nonempty path); paid all-path open-loop oracle; paid text open-loop oracle; and paid text-feedback oracle. They are target-aware offline diagnostics, not deployable policies. Actual tree enumeration cost is recorded separately. If a paid oracle cannot beat fixed on this sample, that architecture cannot beat fixed on this sample even with perfect target foreknowledge. A positive oracle gap only identifies possible headroom; it does not establish a learnable conditional advantage.

The exact gap decomposition for an executed policy is its selected-trace gain with query charges removed, minus its actual query price. This counterfactual holds actions fixed; it does not claim a different cheaper controller would choose the same actions.

## Evidence, bounds and invocation

CUDA is mandatory. Source work is bounded by 480 seconds. Record actual torch/device identity, all frozen-state hashes before and after, all successful fit stages and phase meters. Retain partial artifacts on error. Output must be absent or empty and separate from both input directories. All executed Linear calls are metered; fixed-path table predictions and actual selected-path execution are compared within a declared 3e-6 utility tolerance.

Artifacts include one result JSON, twelve controller checkpoints, compressed numerical evidence for every evaluated run/split, and a SHA256/size manifest. Record the frozen protocol hash in the result. This protocol and its runner must be committed before the new GPU run.

```sh
python run_control_v2.py --base-source run_neural_portfolio.py \
  --residual-source run_residual_refinement.py --base-results ORIGINAL_DIRECTORY \
  --residual-results RESIDUAL_DIRECTORY --protocol PROTOCOL.md \
  --output control_v2_outputs --request-id FROZEN_REQUEST_ID --max-seconds 480
```
