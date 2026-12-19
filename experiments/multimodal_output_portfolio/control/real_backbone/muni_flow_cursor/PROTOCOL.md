# Frozen MUNI feature-flow cursor conformance protocol v1

## Question and boundary

Verify that a budgeted, resumable inference cursor preserves the numerical
trajectory of the actual upstream MUNI feature FlowDecoderAdapter.sample.
This is an interface/numerical integration experiment, not a pretrained model
quality test. No MUNI checkpoint, external image renderer, audio renderer,
Gemma text decoder, natural media dataset, training or HIA execution is used.

Pin KAIST-Visual-AI-Group/MUNI commit
581bcab7921f2046342c294dc4559c806d5e301c:
flow.py Git blob 1a159225ca2c8322f024a24d00e5d55afc52e662;
core.py b673cb78e8c74f16de1de37cadb8ce0de7a5b045;
ops.py 176e72f4be47ff3f0e1bbaccae19192f581eded0;
LICENSE 70b25de0fad24f73b6163614dc64a7183f25495f.
Retain original source bytes and MIT notice.

Execute unchanged AST definitions of BaseDecoder, make_sequence_grid_pos,
JiTFlowScheduler, make_timestep_schedule, FlowSampler, FlowDecoderAdapter.
This narrow source loading avoids importing the unrelated text/image stacks.
Use actual Torch and einops.rearrange, without a mathematical compatibility
stub. The fixture backbone is a deterministic, frozen, nonlinear Torch module,
batch2, feature width8, context width6, fixed seed981201.
It is deliberately not presented as a trained foundation model.

## Frozen test grid and checks

384 decoder configurations: dtype float32/float64; prediction x0/v;
Euler/Heun; CFG scale1/4; noise scale0.5/1/2; CFG rescale0/0.5;
steps1/7; timestep grid linear/cosine. No case or tolerance selection.
Compare exact final tensor bytes against upstream sample with the identical
initial noise, context, model tensors and scheduler configuration.
The final decoder integration step must be Euler, including one-step plans.

For every case:
* measure upstream and cursor denoiser calls;
* compare the direct prediction
  (steps for Euler; 2*steps-1 for Heun) * (1 if CFG=1 else2);
* reject an underfunded first step before any denoiser execution or state change;
* checkpoint and restore after every accepted step;
* require final equality, exact call count, ledger consistency and unchanged
  model registered tensors.

NFE is one denoiser call over the complete batch, not one example or one
diffusion timestep. Also report batch_size*NFE. NFE excludes normalization,
encoder/condition creation, policy/value calls, preview/rendering, copying and
serialization; wall time covers these experimental checks. Unequal denoisers
cannot be compared solely by NFE.

Additional deterministic cases cover: early STOP retaining the intermediate
latent, STOP persistence through restore, model/context identity mismatch,
ledger corruption, frozen model mutation, sampler mutation, a second-slope
exception with attempted model calls charged, and a nonfinite successor.
A failed step is terminal and retains the prior accepted latent. No retry
silently receives free compute. Snapshot identity is a consistency contract,
not an authenticated serialization or an adversarial memory boundary.
The caller must keep the model and cursor internals private and immutable.

## Environment and outputs

Use the existing isolated ROG Torch2.14.1+cpu interpreter, one CPU thread,
1GiB process cap and180-second source bound; no existing environment change.
If einops is missing, stage the official pinned einops0.8.1 wheel in this
experiment's private vendor directory, with the PyPI wheel SHA256 recorded
and verified. Do not install it into the shared interpreter.
No new GPU allocation is justified for this small deterministic interface test.

Freeze cursor, verifier and protocol before scientific execution. Save all384
case identities, upstream/cursor final arrays, exact NFE counts, complete
failure-case outcomes, source/dependency hashes, timing and manifest.
Preserve failure artifacts. A correction gets a new source version and receipt;
do not hide earlier failures or relax exact-equality criteria after results.

## Interpretation

Successful conformance would establish a bounded feature-flow stepping
interface. It does not establish good early-stopping output, benefit from a
portfolio policy, learned NDU values, multimodal semantic coherence, faster
generation, full MUNI deployment, or an HIA-native sampler.

MUNI's encoder posterior is conditioning information; a flow decoder still
has its own noisy initial state and integration clock. A deployable NDU state
must retain both, plus model/context identity, scheduler, random-state policy
and full resource ledger. Returning an intermediate flow latent is not the
same operation as rendering a finished image.
