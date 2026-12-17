# Prospective MUNI natural-image feature reconstruction and retrieval pilot

Protocol ID: muni-natural-image-feature-quality-v1.
Status: reviewed prospective scientific contract. No quality output has been
observed at source freeze. The normal CPU reference route is selected through
explicit admission, after the normal cloud route could not admit these exact
large assets. Transfer, dependencies and science have separate frozen identities
and receipts. A partial cohort is never a successful planned pilot.

## Scientific scope

Test whether the released MUNI image posterior and image flow retain the
identity of eight real public photographs when driven by the exact raw-image
feature basis used by MUNI. This moves beyond synthetic-feature cursor
equivalence: the input is a decoded photograph, the target is its measured
OpenAI CLIP ViT-L/14 feature, and the generated object is an image FEATURE.

This is self reconstruction and gallery retrieval. It does not produce pixels,
captions, audio or video, and is not a multimodal generation benchmark.
Identity copying is an attainable ceiling because input and reconstruction
target are the same measured feature; therefore successful reconstruction
alone cannot establish generative superiority or optimal portfolio control.
The eight public fixtures are not asserted absent from either pretrained
training corpus. Report a small descriptive mechanism pilot, not general
heldout accuracy, OOD generalization, learned alignment, or a foundation-model
NDU training solution.

No training, fitting, checkpoint choice, hyperparameter grid selection or
result-dependent image replacement. All predeclared costs and negative results
remain in the report. Existing unknown cloud/runtime requests are not repeated.

## Exact pretrained identities

MUNI:
- Official code commit 581bcab7921f2046342c294dc4559c806d5e301c.
- Official released checkpoint 32V/MUNI revision
  052aabbb6f07673a671edae187280a4196fb5917.
- muni_poe.pth, 1,315,848,919 bytes, SHA256
  067063aa20bfd2c78f00557e21458228aa7e6db5c1542661b9fd3d13912ad523.
- Restricted inventory manifest SHA256
  61d829d87ba0e693b268ad60600b6d3ed06326358531d565aef06f2327c90bee.
- Use the reviewed original-component loader, Git blob
  110e88133373ddc78a04f12de9d110116fd2cccf, and exact key map
  79a0a44d2899591fa164a3998ad171fc1d1c64df, to load only
  model/encoders.image.backbone. (29,924,864 parameters, 28 tensors) and
  model/decoders.image.backbone. (69,275,136 parameters, 75 tensors).
  The selected MUNI parameter total is 99,200,000.
- Reuse unchanged upstream residual-encoder, posterior split and flow class
  bodies already bound by the component study. Strict state-key, shape and
  inventory logical-tensor-hash checks are mandatory; construct on meta and
  assign actual checked float32 tensors. No random initialized model parameter
  may survive. Dropout disabled, eval, gradients disabled.
- Prior actual-component execution passed and was published in commit c321b38.
  Bind prerequisite_summary.json SHA256
  ecdc367d287eb498489734ca92318f368019243af8b99d323d38129a37ae969d,
  original summary Git blob9e13e11a3c74548715cd719db9bad8f286c2e176.
  It used actual weights with synthetic features, not natural-media quality.
  Reuse the completed prerequisite without rerunning it.

Image foundation encoder:
- Exact OpenAI CLIP ViT-L/14, 224 input, 14-pixel patch, visual width1024,
  24 transformer blocks, 16 attention heads, projected output width768.
- Official CLIP source commit d05afc436d78f1c48dc0dbf8e5980a9d471f35f6.
- Official ViT-L-14.pt content SHA256
  b8cca3fd41ae0c99ba7e8951adf17d267cdb84cd88be6f7c2e0eca1737a03836,
  as bound in the official clip.py model registry.
- Require a normal verified cache file, previously present or obtained by the
  separately frozen bounded official acquisition. No model-name downloader.
  Check full SHA and require the known JIT-state extraction format; no unsafe
  pickle fallback and no JIT forward.
- Construct the unchanged official VisionTransformer(224,14,1024,24,16,768)
  on meta. Bind ALL visual.* parameter/buffer keys, exact shapes and tensor
  hashes. Apply pinned convert_weights on meta FIRST, cast each state tensor
  to that canonical target dtype, then strict load_state_dict(assign=True).
  This reproduces official build_model's target-dtype copy behavior without
  constructing the unused text tower. assign=True must not accidentally
  preserve a source dtype which official copying would cast.
  Release unneeded JIT/text/native references before CPU visual.float(),
  exactly the CPU post-build operation in official clip.load. CUDA retains
  canonical native half affine and full LayerNorm behavior.
- Preserve source/native/active tensor hashes and dtypes, and hash every
  active tensor again after the one image forward. Complete exact class,
  state and conversion correspondence does not assert universal GPU/CPU
  bitwise equivalence. The full text+image CLIP application is out of scope.
- On CUDA retain the official CLIP precision behavior: affine/convolution
  weights in float16, LayerNorm's official float32 accumulation, final feature
  cast to float32 before MUNI standardization. Record actual library versions.
- Verify visual.conv1 shape(1024,3,14,14), 24 blocks, projection(1024,768),
  resolution224 and actual visual parameter count303,966,208.
- No ViT-B/32 evaluation model, OpenCLIP substitute, 336px variant, alternate
  768-dimensional model, or random feature may replace this basis.

Original feature statistics:
- assets/image_text_audio/stats/unclip_img_mean.pt:
  Git blob30126e8a3869608e192798c9e6638118dbbfab57, 4297 bytes.
- assets/image_text_audio/stats/unclip_img_std.pt:
  Git blobb3013c8629a4de12a0df17878be4ec2a1a6ffb27, 4292 bytes.
- Small official bytes have now been independently inspected without Torch or
  neural execution: mean file SHA256
  c527e28857926ac5e46ea28aa7362600d582685d10dafcf58d1fb45b9b2ab357;
  std file SHA256
  e02f59a07ebd5df04425f0243e48283375bda00aeba33e62987f108d46a49763.
  Both are float32 shape(1,768); std range[0.1969090551,1.6750005484].
  The corresponding logical-tensor identities and exact CLIP source hashes
  are in official_asset_bindings.json; inspect_small_assets.py reproduces
  those checks from supplied local bytes using the frozen narrow reader.
  This inspection does not establish a runtime cache location.
- Bind to the same MUNI commit. These are feature-normalization statistics,
  not the HF FID reference-statistic files. Require finite float32 shape768
  (accept original1x768 then reshape), strictly positive std. Record file
  SHA256 and exact tensor hashes at execution. Use weights_only loading.
- Named-path metadata job1a2762ef05b-10ced-1ad71 observed the exact default
  CLIP cache file absent; preserve named_cache_stat.json. The earlier broad
  discovery job1a275e8e299-10ced-1ab12 remains unknown and is not repeated.
  No global cache absence is inferred. Every admitted asset requires its
  own complete byte identity irrespective of file name.

Source evidence:
[official feature extraction](https://github.com/KAIST-Visual-AI-Group/MUNI/blob/581bcab7921f2046342c294dc4559c806d5e301c/scripts/data_prep/image_text_audio/features.py),
[feature data guide](https://github.com/KAIST-Visual-AI-Group/MUNI/blob/581bcab7921f2046342c294dc4559c806d5e301c/docs/data.md),
[image configuration](https://github.com/KAIST-Visual-AI-Group/MUNI/blob/581bcab7921f2046342c294dc4559c806d5e301c/configs/image_text_audio/base.yaml),
[CLIP loader/preprocessing](https://github.com/openai/CLIP/blob/d05afc436d78f1c48dc0dbf8e5980a9d471f35f6/clip/clip.py),
[CLIP visual architecture](https://github.com/openai/CLIP/blob/d05afc436d78f1c48dc0dbf8e5980a9d471f35f6/clip/model.py).

## Public image cohort and acquisition bounds

Use exactly the eight photographs listed in image_assets.json, in its fixed
order: astronaut, camera, Chelsea cat, motion-blurred clock, coffee, grass,
Hubble deep field, rocket. The original scikit-image registry provides exact
content SHA256 and immutable GitLab revision URLs. These identities were
fixed before acquisition or quality output. Grayscale photos use the same
official RGB operation.

The registry is pinned to scikit-image/scikit-image commit
9d3d93d2c739288b0fa16c6505c79c5d954ec676,
src/_skimage2/data/_registry.py Git blob017d268bc4b9f07cc9bb82318e9f0bee961871cd.
Registry URLs point to data revision5c090b56df3988d988ff97928e2ef2d2cbe38e1b.
Retain provenance/credit from the corresponding pinned _fetchers.py
Git blob727cb25ce4d3169f17a72bd8e24464a161f6b88a:
astronaut/Hubble NASA public-domain photographs; camera/Chelsea/coffee/grass
CC0; clock and rocket released to the public domain according to that source.
Preserve the upstream notices; no model weight is republished.

The separately frozen acquisition uses8MiB per image,32MiB total image
content,120seconds network and normal HTTPS redirects. Its first attempt
terminated at the original120-second cap after six verified images.
SMALL_ASSET_RECOVERY_PROTOCOL.md freezes one explicit remaining-asset
transport repair, preserving that failure and partial bytes. All scientific
identities remain fixed. The repair completed all eight photos and two stats;
the actual receipts, hashes and Pillow decoding are admission prerequisites.
No successful six-image subset, replacement or download_all().
Transfer, dependencies, admission and science have separate receipts. No
statistical split is needed because nothing is trained or selected.

[registry](https://github.com/scikit-image/scikit-image/blob/9d3d93d2c739288b0fa16c6505c79c5d954ec676/src/_skimage2/data/_registry.py)
and [image provenance](https://github.com/scikit-image/scikit-image/blob/9d3d93d2c739288b0fa16c6505c79c5d954ec676/src/_skimage2/data/_fetchers.py).

## Fully specified feature and target path

For each image i:

1. Open with Pillow, convert RGB, then the exact returned official CLIP
   preprocess: shorter-side resize224 with bicubic interpolation, center
   crop224, RGB conversion, ToTensor, and channel normalization using
   mean(0.48145466,0.4578275,0.40821073) /
   std(0.26862954,0.26130258,0.27577711). No augmentation or crop search.
   Preserve raw file hash, decoded-pixel hash, input dimensions and224tensor.
2. Execute the actual CLIP image branch once. Let g_i be its projected,
   UNNORMALIZED float32 768-vector. Do not L2-normalize before MUNI.
   Preserve g_i and its norm.
3. f_i=(g_i-original_mean)/original_std is the standardized MUNI input and
   self-reconstruction target. Save its exact tensor and hash.
4. Run the released image encoder once for all8inputs. Split the1536 output:
   mu is first768, logvar=clamp(last768-2,-15,5). Shapes are(8,1,768).
   Save encoder output, mu, logvar and unchanged selected weight hashes.
5. The image flow outputs a standardized768feature f_hat. Convert only for
   raw-feature metrics by g_hat=f_hat*original_std+original_mean.
   No StableUnCLIP pixel renderer or any text/audio decoder is loaded.

The separate MUNI metric helper uses a ViT-B/32 encoder and L2 normalization.
It is not the representation being reconstructed here.

## Predeclared generation grid and paired controls

Eight requests remain in one ordered batch. Three flow-noise seeds:
1011101,1011102,1011103. For seed r create initial noise with an explicit CPU
Torch generator seeded r, shape(8,1,768), dtypefloat32; then transfer once.
Create posterior epsilon from an independent CPU generator seeded r+10000.
Save all six noise arrays. No noise is selected by output quality.

Two posterior contexts:
- mean: z_i=mu_i;
- sampled: z_i=mu_i+exp(logvar_i/2)*epsilon_i.
These are distinct inference contracts, both fully reported, with no
after-the-fact choice of the better one.

Two context assignments:
- matched: use each request's own z_i;
- cyclic control: use z_(i+1 mod8), keeping initial flow noise and target i fixed.
This is a paired intervention on conditioning. Record retrieval of both the
original target i and the shifted-context identity. Never substitute zero
vectors for a missing-context call or treat them as an unconditional branch.

Three complete sampler plans: steps1,7,25. All use exact released image
settings: class0/null1, feature layout, v prediction, noise_scale1, Euler,
linear grid, CFG4, rescale0 and denominator floors0.05. Each plan starts from
the same saved initial noise for its paired comparison and integrates to the
terminal endpoint; a one-step complete plan is not the first prefix of a
25-step plan. Use unchanged upstream FlowDecoderAdapter.sample. The CFG null
branch passes context=None with the same class label for contextual decoders.

This gives3noise seeds x2posterior types x2context assignments x3plans =
36 batch trajectories and288 final generated feature rows. Do not repeat the
already completed cursor/HIA conformance grid in this quality experiment.
No adaptive policy or target-dependent stopping is used.

## Metrics, baselines, and retained outcomes

For every generated row retain:
- standardized mean squared error to f_i;
- raw-feature cosine similarity to g_i, using float64 metric arithmetic;
- full cosine similarity vector against the eight measured target g_j;
- exact stable gallery ranking, R@1,R@3,reciprocal rank, target rank,
  and shifted-context rank;
- norm of generated standardized/raw vectors and all finiteness results.

Gallery cosine is the primary retrieval definition; stable ties use earlier
fixed cohort index. A zero norm gives a declared undefined-cosine flag and
failed retrieval, not an epsilon-normalized claim of a valid match. Retain
raw features so any such edge case is independently inspectable.

Baselines: identity-copy f_i (attainable reconstruction ceiling), standardized
zero/original-training-mean feature (8rows), and the saved initial noise
before flow (3x8rows). They receive exactly the same metric calculations.
They are not pretrained generation results.

Report all eight paired matched-minus-cyclic effects, separately by plan,
posterior type and noise seed; then image-level averages across the three
noise draws. Images, noise repeats and posterior variants are correlated.
No significance threshold or population confidence claim. Preserve all
failures and negative effects. High self-retrieval only shows that this small
measured feature loop retains its conditioning image identity.

## Exact bounded compute plan

Normal Colab/Kaggle remain the first resource choices. The inspected normal
Colab route retains its32MiB file limit and has no admitted exact large-cache
option. No splitting, limit changes or alternate encoder. The parent reviewed
a normal host CPU reference route, selected solely on resource availability
before any quality output.

Frozen supported routes:
- cuda_t4: actual T4, official native CLIP half affine/full LayerNorm,
  MUNI float32, one CPU thread, RAM8GiB, GPU peak12GiB.
- cpu_reference: one CPU thread, actual Torch2.14.1+cpu, official native build
  then .float(), MUNI float32, MemoryMax4GiB. Report CPU reference outcomes
  and actual CPU time; make no CUDA speed or throughput inference.

Both enforce source science300seconds, supervisor360seconds, eval/no gradients,
TF32off and deterministic algorithms, without AMP or torch.compile. Imports
fall within the outer bound; source time includes model binding, preprocessing,
neural work, metrics and artifact serialization. Admission is a separate
120-second read-only check. No silent fallback of model/device/dtype/grid.

Bound CPU residence by dropping unneeded JIT/text/native references before
the official CPU upcast. Execute CLIP once on all8images, verify every active
weight unchanged, release it, then bind the99.2M MUNI subset. Retain exact
measured features. This is a memory arrangement, not another architecture.
Record the actual supervised cap and RSS; an estimate is not a guarantee.

Use unchanged pinned _convert_image_to_rgb and _transform bodies with real
torchvision transforms and Pillow. Omit unrelated tokenizer/download imports,
not preprocessing semantics. Runtime resolves missing packages normally in an
isolated vendor directory, retains the existing Torch version, and records
wheel/install receipts. Freeze actual package versions/module paths before
the first quality output. Missing/incompatible libraries stop admission.

Official CLIP acquisition is separate and has its own fixed-SHA1GiB/600-second
contract and terminal receipts. A failed transfer is not neural execution.
Any explicitly frozen transport recovery must preserve the same full-file
SHA, all earlier failures, resource totals, and no-scientific-output boundary.

Dense mathematical MAC plan (not hardware throughput):
- CLIP/image: patch conv154,140,672; transformer projections/MLPs
  77,611,401,216; QK/AV attention products3,246,440,448; final projection
  786,432; total81,012,768,768. Execute once per image,8times.
  Formula usesL257,d1024,24blocks:24*(12*L*d*d+2*L*L*d)+patch+projection.
- MUNI image encoder/request:29,884,416, execute8times.
- Image-flow conditional call/request:69,206,016; no-context call:
  68,026,368. The latter skips the two context projections.
- Three plans use2*(1+7+25)=66 batch denoiser calls per
  noise/posterior/context configuration. Twelve configurations give792 batch
  NFE and6,336 sample NFE. Flow dense total434,752,192,512.
- All neural dense total1,083,093,417,984.
- One gallery matrix for288generated+40baseline rows against8targets adds
  328*8*768=2,015,232 MAC. Combined neural+gallery1,083,095,433,216.

Verify actual invocation counts and shapes. For CLIP, nn.Linear hooks alone
are insufficient: MHA invokes functional QKV/output projections, and visual
projection is a Parameter matmul. Bind these exact operations through the
pinned module body and observed batch/token/head dimensions; record Conv,
attention and parameter-matmul contractions separately. Do not omit CLIP,
context projection or unconditional CFG work from a claimed total.

Bias, LayerNorm, activations, softmax, RNG, decoding/resizing, normalization,
MSE, serialization and memory movement are outside dense MAC and separately
timed; zero omitted MAC never means free work. Record GPU/CPU times, peak
memory, file sizes and actual Torch/torchvision/Pillow/CLIP versions. Preserve
native precision and all point-operation distinctions in interpretation.

## Artifacts and admission status

Freeze implementation, this contract, image_assets.json and cost_plan.json
before any quality output is examined. Save original input hashes/notices,
actual cache/source/stat identities, preprocessed pixels, raw/standardized
targets, posterior tensors, all initial noises, all generated features,
all gallery score/rank arrays, per-image controls, exact ledgers/times, weight
immutability checks, failures, and a full size/SHA256 manifest. Weight files
remain in the admitted task cache and are external dependencies, not Git assets.

Before execution, admit_quality.py verifies the eight photos and both stats;
full exact CLIP and MUNI files; unchanged upstream code; the completed MUNI
prerequisite; real installed dependencies; prospective device contract and
current memory snapshot; and a new science output directory. Hash source,
dependency, resource-evidence and asset paths into immutable admission.
Memory availability is a snapshot, not a reservation; the normal supervised
job enforces the cap.

No generation success or quality value is asserted by this prospective
contract. Failure preserves partial artifacts with complete=false. All36plans
are required; a completed subset is not presented as the full pilot.

## Prospective precision admission amendment (2026-12-17)

This amendment is frozen before the first natural quality output. It changes
precision admission and its recorded evidence, not the eight images, 36 plans,
seeds, grids, CFG, metrics, model weights, cost formulas or resource limits.

Both admission and science use the same source-bound quality_precision.py.
They explicitly select highest float32 matmul precision and check the effective
flags, with CPU/CUDA autocast disabled and CUDA matmul/cuDNN TF32 disabled.
On cpu_reference, MKLDNN matmul and convolution must both report ieee:
the MUNI MLP uses matmul and CLIP's patch embedding includes Conv2d.
No undeclared none, high, medium, BF16 or TF32 setting is accepted for these
CPU operations. No mixed-API exception is swallowed as a successful admission.

This distinction is pinned to PyTorch v2.14.1 Context.cpp
(blob1198069340f1c51765938e15a28a6af34f1dac02), Context.h
(blob5e60f3db9b0eb2363c2ac68a12c4b7b49efa1d23), and the MKLDNN backend
(blob6c7326496a50727ad782e51891d245fc996908ba). The legacy CUDA allow_tf32
setter alone does not update MKLDNN matmul; highest does. MKLDNN convolution
has a separate effective precision setting. Its legacy allow_tf32 field is
not used as a substitute for the CPU per-operation settings.

Admission records the actual profile and binds the helper's bytes. Science
requires a new matching admission, explicitly configures its own process, and
checks precision at the existing cooperative guards, before/after the image
encoder and every flow call, and after the CLIP call. These are boundary
checks, not a claim to detect transient internal changes that are restored
before a check. No extra neural forwards, optimizer steps or random draws are
introduced. Guard overhead counts toward the original science time limit.

These settings do not change the declared native-half CLIP on cuda_t4 or
CPU CLIP upcast, and do not claim bitwise identity between devices. A missing
API, incompatible inherited global setting, unavailable dependency or failed
check stops admission/execution with its original error and partial artifacts;
there is no silent numerical fallback. The standalone scripts own their
process configuration; they do not claim to restore arbitrary caller flags.
Prior source and failed transfer receipts remain historical evidence. This
pre-execution source repair is not a natural experiment or a successful run.

## Final publication deadline amendment (2026-12-17)

This second amendment is frozen before the first natural quality output. It
changes only completion publication and its failure evidence. The eight images,
36 plans, every seed, asset identity, metric, precision route, dependency,
300-second source cap, 360-second outer cap and 120-second admission cap stay fixed.

The source's final 300-second observation now follows all NPZ and binding JSON
serialization, result.json, the manifest's complete file hashes, the manifest
write, and both final result/manifest descriptor hashes. A late successful
provisional report is demoted to complete=false and exits 4. Exactly one
failure-only publication is permitted to retain an updated result and matching
manifest; it does not repeat preprocessing, model calls, samples or plans.
The manifest excludes itself during both initial and failure publication.
An I/O failure also forces failure. If even the failure receipt cannot be
written, the available partial files remain and stdout reports null descriptors
and publication_complete=false; it never claims those files were committed.

The existing result.elapsed_seconds is explicitly labeled as an observation
before final result/manifest publication. The retained stdout adds
final_publication_observed_seconds, source_deadline_met, publication_complete,
final_publication_attempts and required_exit_code. Only a completed publication,
a non-late final observation and the original full scientific completion can
produce exit 0. The final stdout write is covered by the unchanged 360-second
outer supervisor. Failure publication may use remaining cleanup time but can
never convert an exceeded 300-second source cap into success.

A separate prospective stdlib-only gate extracts this one pinned helper from
the source AST without importing the natural runner, Torch or NumPy. Its fixed
eight fixtures cover normal completion, exactly 300 seconds, overruns caused
by the result write, manifest write and final descriptor, a prior science
failure, a single injected manifest I/O failure, and permanent result-write
failure. These are clock/I/O fixtures and byte-integrity checks, not neural
execution or a second scientific cohort. No execution is asserted by this
amendment or its source freeze.

The separate admission path has the corresponding correction: its receipt
save and final descriptor hash precede the last 120-second observation.
A late or failed admission publication forces complete=false and a nonzero
return, with at most one failure-only receipt publication. Admission stdout
records its final observation and is covered by its normal outer supervisor;
no asset, package, tensor or model operation is added by this correction.
The same first engineering gate keeps the original eight final-result fixtures
and adds four admission fixtures: normal completion, exactly 120 seconds,
overrun in the final descriptor and permanent admission-write failure.
This explicit pre-execution expansion produces twelve cases in one gate.
The earlier eight-case candidate was not executed or used as evidence.
