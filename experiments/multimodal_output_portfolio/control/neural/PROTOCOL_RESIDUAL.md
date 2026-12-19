# Anchored residual experiment: frozen protocol

New bounded mechanism experiment; no execution submitted by its author. Original sources `9ba7ff07…` and `3dd126ff…` stay unchanged. The executable was independently reviewed and frozen before runtime submission at SHA-256 ad5069bf236ee16b103a0def0dea2654886e0de7d7d24cfa521fc1cc6d67603e. Syntax and source/accounting review have passed; numerical execution remains a separate evidence stage.

## Model and accounting

Reuse all six original generators (seeds 11/23/37 × Hepta/ordinary). Verify original result SHA `4b2f011a81c2ce97ea4d1166ef5abd73a5bca0abe3f6ecde8d2358051c5f2138`, source, manifest and checkpoint hashes. Freeze every original weight and preserve initial outputs as the STOP anchor.

Each branch receives a `Linear(8w,w)` drive from own current latent, its four core states and the other three latents. Pass through tanh and the frozen original core, then a zero-initialized `Linear(w,w)` and tanh produce a residual added to the previous latent. The frozen original head decodes it. Core/head input gradients remain enabled during adapter fitting. A zero-residual identity check is required.

The `latest` arm uses other branches' current latents; `initial_only` uses their saved initial latents. Dense matrices, 5,280 new parameters, initial tensors, training batches and ordered paths match. Both see own current state. Original registered frozen parameters are 11,512; its four old 156-parameter local drives remain for checkpoint identity but are not executed. Historical core interpretation remains exact frozen-interval first passage plus approximate interval-end-reset-mean recurrence.

Each full-state critic is 255→8→5: 2,093 parameters and 2,080 dense MAC per call. Two separate critics give 4,186 deployed parameters. Initial MAC=10,368; action MACs=`[3504,3504,3600,5328]`; hard cap **25,184** admits all 16 ordered pairs even with two critic calls. STOP decisions are charged. Initial decodes and each refinement's decoder are included.

Absolute price **κ=.01/18336** stays fixed. Selection/evaluation use `net=U−κ MAC`; `U=.55 mean(exp(-loss))+.45 product(exp(-loss))`. The larger cap does not dilute price. This is risk-neutral terminal utility, not recursive NDU/FBSDE. Linear hooks verify forward MAC; analytic training contractions and synchronized time are separate. Special/scalar operations, memory and optimizer operations are excluded from dense MAC. CUDA is mandatory, with a 540-second work bound.

## Data and fixed training

Fresh noise, unchanged finite support: 60 IID and four OOD clean combinations. This is not foundation-model validation.

| Purpose | Seed | N |
| --- | ---: | ---: |
| Adapter train | 810101 | 1024 |
| Checkpoint/fixed-path select | 810202 | 256 |
| Independent development gate | 810303 | 256 |
| Terminal critic train | 810606 | 1024 |
| Root critic train | 810707 | 1024 |
| Sealed test | 810404 | 256 |
| Sealed OOD | 810505 | 256 |

Adapters: exactly 256 steps, batch64, AdamW lr=.001, wd=.0001, clip1. Each 16-step block covers all16 ordered two-action paths once, with seeded shuffle. Arms share batches/path order; hash retained. Let U0 be detached initial utility, U1/U2 the two stages, d1/d2 actual latent residuals. Loss:

`−(mean(U1)+mean(U2))/2 + .5*(mean(relu(U0−U1))+mean(relu(U0−U2))) + 1e−4*(mean(d1²)+mean(d2²))/2`.

Select among checkpoints64/128/256 and all21 fixed paths by maximum **mean** net utility of one fixed path. Mean precedes maximum; no per-target oracle maximum chooses the checkpoint. Ties prefer earlier checkpoint and STOP-first order. Charge all256 steps even if selecting an earlier checkpoint. This objective and frozen anchor do not guarantee every refinement helps every request.

## Gates and causal control

Complete all12 adapter fits first. If every best fixed path is empty with no positive selected net gain over STOP, record `refiner_gate_failed_no_controller_or_test`: no critics, no tests, no extension. This is a sufficient engineering screen, not proof that no conditional policy could help.

If any nonempty path has positive selected net gain, fit the same two-stage causal controller for **all12 runs**. Each critic: 120 fixed AdamW steps, batch128, lr=.003, default wd=.01, clip1. Terminal labels evaluate stop/refine using only training targets, without future maximum. Freeze terminal; root labels choose future actions with its features-only policy, then score those fixed paths with independent root-training targets. No price grid. Deployment uses the same frozen terminal.

Independent validation-gate reports STOP, equal rotation, selected fixed and causal. Each of four mode×arm groups passes only if causal-minus-STOP and causal-minus-fixed both have positive three-seed means, and each comparison is positive in ≥2/3 seeds. Report every group/seed, including failures. This is a development decision, not statistical significance.

If all four groups fail, do not open test/OOD. If any passes, evaluate **all12 runs and all four strategies**, once, on both sealed splits. Never test/report only winners. Test data are instantiated only after this gate. No further fitting, threshold search, larger budget or experiment expansion follows either gate result.

## Deliverables and invocation

Emit complete/partial result JSON and manifest; 12 selected adapter checkpoints; and12 two-critic checkpoints only if that stage is reached. Retain all checkpoint/path selection tables, training logs, per-request utility/net/MAC/trace, original/frozen tensor hashes and phase accounting. First-validation-request latency has three serial repeats, not p95. Report actual execution and all gate decisions regardless of sign.

The output directory must be empty or absent and must not overlap the frozen input directory. The zero-residual assertion concerns output identity; internal core state can update. Record gradient-enabled forward MAC separately, with combined dense contractions equal to all-forward + analytic-training-dense − gradient-enabled-forward. This includes initial encoding under no-grad without double-counting fitting forwards, but still excludes special/scalar/optimizer work.

Before importing PyTorch, set `CUBLAS_WORKSPACE_CONFIG=:4096:8`. Bind the original artifact manifest to SHA `520ddcf4982d881eb9daa7b4fe6543830904ceb999d02b050e004acf12536c1d`. Partial records count only successful optimizer steps, starting at zero. If controller evaluation is reached, save the predetermined validation-gate810303 example0 for every seed/mode/arm: inputs, targets, STOP and causal predictions, traces and MACs. Reuse existing assessed outputs, without extra inference or inspecting sealed test data. These previews are validation evidence, not test performance claims.

The 255 critic features do not explicitly duplicate saved anchor latents. In this depth-two experiment the second decision still has three unchanged branches, and all four initial latents are identical, so the anchor is recoverable. A longer horizon or distinct initial branch latents would require including the additional transition-dependent memory; the present full-state wording does not establish that broader contract.

```sh
python run_residual_refinement.py --base-source run_neural_portfolio.py --base-results ORIGINAL_FULL_DIRECTORY --output residual_outputs --request-id FROZEN_REQUEST_ID --max-seconds 540
```

The script needs the unchanged base source and original result/manifest/six checkpoints. Expected T4 work is minutes with a 540-second bound; no measured runtime is claimed before execution. Local verification currently covers syntax and source/accounting review; this workspace has no PyTorch.
