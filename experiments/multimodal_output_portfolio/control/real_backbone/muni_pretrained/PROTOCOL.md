# Prospective real MUNI feature-component and cursor conformance

Protocol ID: muni-pretrained-feature-cursor-v1. This is an actual released-weight integration study with synthetic feature inputs. It is NOT a natural-media evaluation, semantic-quality result, Hepta-neuron replacement, NDU training experiment or full MUNI installation.

## Fixed identities and prerequisites

Use MUNI code commit 581bcab7921f2046342c294dc4559c806d5e301c and the exact class/function bodies retained in upstream sources. The feature architecture is the released image_text_audio base configuration: three 768→2048→1536 residual encoders with three blocks; 768-wide prior flow depth 6; image flow depth 10; deterministic audio feature decoder depth 6. Text Gemma/prefix generation and external image/audio renderers are excluded from this component gate; video is absent from this MUNI release configuration.

The only permitted checkpoint is 32V/MUNI revision 052aabbb6f07673a671edae187280a4196fb5917, muni_poe.pth, 1,315,848,919 bytes, SHA256 067063aa20bfd2c78f00557e21458228aa7e6db5c1542661b9fd3d13912ad523. Require a complete preceding restricted inventory. Preserve the earlier download-timeout result separately. Read with torch.load(weights_only=True, mmap=True, map_location="cpu"); do not add safe globals or execute remote checkpoint code.

A frozen explicit checkpoint-key map binds each of the six components to its exact inventory prefix. Each component must have a complete, shape-identical, float32 state dictionary, with no missing or unexpected entries. Construct on meta and assign actual checked tensors; random initializer values cannot survive a successful strict load. Verify logical tensor hashes against inventory before and after forward. Report selected parameter/tensor counts separately from total checkpoint elements and from the unexecuted text modules.

The source loader executes unchanged selected AST definitions from MUNI and timm. The timm Mlp and _ntuple definitions are pinned from commit cc623b8a285866c323d99c8c13034d74b06bac8b (source version 1.0.33.dev0); MUNI imports this Mlp through vision_transformer. Exact source and extracted AST hashes are retained. This uses those selected definitions with the installed Torch, not the authors' entire dependency environment. Retain MUNI MIT and timm Apache license texts.

## Inputs and exact execution plan

CPU, float32, eval, gradients disabled, one Torch thread, deterministic algorithms. No optimizer or parameter updates.

A CPU Torch generator seeded 982001 creates three ordered (text, image, audio) standard-normal feature arrays of shape (2,768). These are synthetic interface inputs and do not carry natural semantic labels or represent measured feature-distribution statistics. Each actual released encoder runs once; the unchanged split_posterior_features with logvar bias -2 and clamp [-15,5] returns its (2,1,768) posterior mean and log variance. Save all inputs and outputs.

A second generator seeded 982002 creates (2,1,768) prior inputs. Evaluate the actual prior denoiser once at times [.25,.75], labels zero, context None. Decode the image-encoder posterior MEAN through the actual audio MMSE component once. This is deterministic mean conditioning, explicitly not a posterior draw or a PoE aggregate. Require all executed outputs finite and geometrically valid; no semantic-quality threshold is asserted.

For the image flow, use the fixed initial noise from a third CPU generator seeded 982003, shape (2,1,768). Four cases are predeclared:
1. Text-encoder mean context, Euler, 25 steps.
2. Image-encoder mean context, Euler, 25 steps.
3. Audio-encoder mean context, Euler, 25 steps.
4. Image-encoder mean context, Heun, 7 steps.
All use the released image settings: feature layout, class label 0/null label 1, v prediction, noise scale 1, CFG 4, linear time grid, denominator floors .05, no CFG rescaling and forced terminal Euler. Context and noise remain frozen throughout each path.

For every case, compare unchanged upstream FlowDecoderAdapter.sample against the resumable FlowCursor. Require torch.equal for the complete final output; preserve mismatches as failure without widening tolerance or selecting a successful subset. Reference and cursor each execute 176 batch denoiser calls (3×50+26); combined total 352 batch NFE and 704 sample NFE at batch 2. Report encoder, prior, audio, all linear contractions, guard overhead and other work separately. No speedup follows from cursor equivalence.

After steps 1 and 12 (25-step cases) or 1 and 3 (7-step case), restore a retained snapshot using the same weights/context/plan and continue. Save eight snapshots' identity/digest records and every accepted step's latent. The pre-existing complete fixture grid remains the broad parameter-coverage test; this released-weight study does not duplicate that grid or imply arbitrary models are covered.

## HIA admission on actual pretrained forwards

Load the already audited query_guard.so SHA256 1a704ead2ee6d3a8db7689377301f58be96e78a37fa65c0a0014ea4024a41e37 through the frozen HiaFlowBudgetGate. Before each of 82 cursor steps, submit a total budget one NFE short of the required full step and require BudgetExhausted with zero model calls and unchanged cursor state. Then admit the step with its declared total budget. Expected 164 native decisions: 82 rejects and 82 admits.

This is an NFE-dimension admission check only. Its zero query/emission reservations do not make encoders, policies, rendering or wall time free. HIA is not recompiled, and Torch still executes every neural tensor operation.

## Evidence and execution

Freeze this protocol, runner, component loader, key map and source bindings before the released-weight forward. Keep the restricted inventory and prior fixture/HIA results immutable. Use the existing isolated CPU venv/private einops vendor; no shared environment changes. Normal HeptaRuntime Colab/Kaggle resources remain the priority for substantial GPU training; this bounded component gate may use the documented ROG CPU fallback while a supported large-model cloud input contract is unresolved.

Bound the source at 600 seconds and the durable process at 660 seconds with one CPU and 4 GiB memory. A capacity/shape/hash/finiteness/equality/timeout failure remains an incomplete result, not a reason to silently alter the contract. Record library versions, actual parameters, exact tensor hashes, all initial/posterior/intermediate/final arrays, NFE/MAC ledgers, HIA decisions, source hashes, phases, wall/CPU time, peak RSS and artifact manifest. Do not place pretrained weights in Git.

Passing this study closes only the specific released-weight binding and feature-flow resume/admission gate. Natural raw-input encoding, text and media rendering, four-modal coverage, calibrated utility/belief, general global control and quality-improving NDU training remain separate requirements.
