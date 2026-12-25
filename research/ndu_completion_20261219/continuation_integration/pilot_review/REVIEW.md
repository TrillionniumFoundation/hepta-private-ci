# Independent review of the fixed text generation pilot

The source reviewed for allocation is `run_cloud.py` SHA-256
`34f1e6058c6c44ba8b8603ce8893e74683ea3e4529773658338ab776a78532cc`;
the self-contained bundle is
`10dae4a249443a8fbd4c6393e5123076506fc158a1f060e1435868b2f6e65540`.
They are frozen in commit `56b2fafc8f1e770a619d4763e92fcc763c3257b2`.
This review did not allocate a runtime, install dependencies, or execute a model.

## Findings closed before allocation

The first reviewed source was
`eb54faf850bd0dfd04aa20c33b2ca397a24b07d8f177c088e1f2beb48f3ce16f`.
Its completed-call counter used the number of retained rows, so an attempted or
completed generation could disappear from the count after an exception. The
final source writes each packet/action/seed intent before calling the model and
separates dispatch intents, synchronized completion, retained output, and
uncertain physical calls. Uncertain usage is never described as zero or retried.

The original runtime manifest was first written in `finally`. The final source
creates all seven named artifacts before long operations and checkpoints stages
and attempts through file flush, file synchronization, and atomic replacement.
A hard process interruption can still prevent the terminal checkpoint; the last
durable state then remains incomplete or uncertain. This is not a claim of
recovery from arbitrary storage failure.

The pinned model accepts EOS token IDs `151645` and `151643`. Comparing only with
the tokenizer's single EOS ID would misclassify the latter. The final source
records the effective generation configuration and checks the actual model EOS
set. It also records synchronized wall time and the CUDA event interval.

The intermediate source
`566d82c88f46afed65c2eaa070ac30d50a26e0354e76d28f8cd989f3a0595ee6`
set `passed` before retaining the final output-freeze marker. Its final diff was
read directly: success is now set after that write, and the exception branch
unconditionally sets failure. Exact observed tokenizer, Jinja, and NumPy versions
and a bounded error message with URLs removed are also retained.

## Input, method, and dependency checks

All 16 ASCII input lengths and SHA-256 identities match `INPUTS.json`. On every
input the declared historical observation mask equals the visible characters.
The unchanged pure projection was exercised on five synthetic candidates for
each input: empty, short, non-ASCII, quoted, and containing control characters.
All 80 checks preserved known coordinates, fixed input length, and ASCII output.
No clean target was loaded for these checks.

The bundle contains the plan, damaged inputs, and execution source. The model
prompt uses damaged text and its own previous response. No clean target,
target-derived answer vocabulary, or scoring function enters the bundle. The
mask projection is an input-based structural operation; it does not establish
the truth of missing characters or semantic correctness.

The fixed model card requires Transformers at least 4.51.0 and documents the
chosen non-thinking sampling settings. Transformers 4.51.3 accepts the chosen
Hub 0.30.2 and safetensors 0.5.3 versions. Its SDPA implementation delegates to
PyTorch. The actual provider Torch/CUDA/device identity and model file hashes
are recorded during execution; this source review cannot establish that a T4
was provisioned or that the provider stack will execute successfully.

The source performs two generations for each of 16 packet identities, with a
fixed seed for each initial and refinement action. The plan preserves historical
development reuse, zero new training, and the limitation to one text decoder
cell. Identical damaged captions at packet indices 7 and 10 remain separate
historical packet identities, not independent evidence of generalization.

## Necessary interpretation of later results

The physical pilot cost includes all attempted calls, dependency installation,
download, model loading, and other measured runtime overhead. A later policy
comparison may report the counterfactual cumulative prefix cost of selecting
the initial or refined output; it cannot erase the pilot's 32 physical calls.
Refinement includes the first call's cost. Partial batches must retain all input
identities and distinguish missing outputs from zero-cost actions.

Raw, cleaned, and known-coordinate projected text are distinct variants. A
projection improvement is not evidence that the decoder recovered the missing
content. The plan makes no new-population, learned transition-law, calibrated
semantic utility, or end-to-end multimodal foundation-model claim.

## Executed failure checks

`verify_recovery.py` verifies the exact final source hash and uses only the
Python standard library. The dependency exception check executes the real source
with the dependency subprocess replaced by a deliberate failure. The terminal
marker check executes the real initialization and final exception handling with
32 explicitly simulated prior records and a failed marker write. Neither test
imports a decoder or runs a provider/GPU/model call.

Both checks exit with status 1, retain all seven artifacts, and keep `passed` and
`outputs_fixed` false. The dependency failure retains zero attempts; the marker
failure preserves the simulated completed/retained counters. Exact results are
in `failure_injection.json`. These are bookkeeping tests, not model evidence.

## Primary dependency sources

- [Pinned model card](https://huggingface.co/Qwen/Qwen3-0.6B/blob/c1899de289a04d12100db370d81485cdf75e47ca/README.md)
- [Pinned generation configuration](https://huggingface.co/Qwen/Qwen3-0.6B/blob/c1899de289a04d12100db370d81485cdf75e47ca/generation_config.json)
- [Transformers 4.51.3 dependency requirements](https://github.com/huggingface/transformers/blob/v4.51.3/src/transformers/dependency_versions_table.py), Git blob `86cc5debec712fb82446d85cac7a7ec063644fe7`
- [Transformers 4.51.3 SDPA implementation](https://github.com/huggingface/transformers/blob/v4.51.3/src/transformers/integrations/sdpa_attention.py), Git blob `9c924c048ad52929a2d0f890a22295d5a56ef505`
