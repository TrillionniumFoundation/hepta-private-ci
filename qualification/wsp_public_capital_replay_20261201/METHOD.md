# One stored public capital edit: fixed replay and two structural ablations

## Question and scope

This draft prepares one published Qwen2.5-0.5B `capital_fable_s2` edit from
`y3nk0/weight-space-programming-study` at commit
`82a218c340b4ba32b5f224d552100090cd70a69e`. The stored delta and published answers
were available before this study. The experiment is a replay of one public
artifact with two predetermined structural ablations. It is not a blind writer
test, an editor run, a reproduction of the paper's 224 runs, or a Hepta NDU study.

The complete 114-item test order must equal the author's saved example list.
The original 16 training items supply the ICL examples, in their original order.
That ICL condition corresponds to the first saved author permutation, not the
reported mean across three permutations. The 30 development items are used
only in the original deterministic maximum-answer decoding-length calculation.
There is no development search, prompt selection, added pair, or refitting.

## Fixed comparisons

The exact author prompt templates `train`, `qa`, `arrow`, and `word_answer` each
receive five conditions, in that order: KEEP, KEEP_ICL16, FULL, KEY_ONLY, and
VALUE_ONLY. Each condition evaluates all 114 test inputs in consecutive batches
of 32, 32, 32, and 18. There are 20 cells, 80 generation batches, and 2,280
retained prediction rows. Wording-specific evaluations are not duplicates:
they change the actual prompt and are explicitly reported in the author code.
The ablation cells are new, fixed comparisons rather than recovered author runs.

The sparse edit has exactly three FP32 vectors, each of length 896. Gate and
up projection edits address row 4234 of layer 14; the down projection edit
addresses column 4234. FULL applies all three. KEY_ONLY applies gate and up.
VALUE_ONLY applies down. Both KEEP conditions apply no delta. The labels
"key" and "value" are structural labels for these MLP components, not proof
that they implement an isolated symbolic key/value memory.

ICL exposes 16 labeled demonstrations at inference while weight-only edit
conditions use zero-shot prompts. These are practical baselines with different
inference information and token work. Results will not be presented as matched
compute, matched prompt context, or an isolated causal comparison of writers.

## Author evaluator and numeric scope

The original `common.py` is preserved byte for byte and its prompt constructor,
greedy generation, delta addition, normalization, and correctness functions are
called directly. Its scorer accepts normalized exact answers and answers
followed by a space or comma. It must not be described as strict generated-string
equality. Raw text, normalized text, answer lists, and correctness flags are all
retained. The author loader and `tasks.py` are never called or imported; the
CAPITAL list is inspected with AST literal parsing only.

The new numeric contract is one load of the pinned public model in FP32 on one
visible T4, eager attention, TF32 disabled, deterministic algorithms enabled,
ordinary greedy generation, no autocast, and the frozen Kaggle image. Declared
release/API ranges are admission conditions. Their inclusion does not claim
that every version in a range has been tested. Actual Python/package versions
and source hashes of Torch serialization, Qwen modeling, model loading, and
generation are saved before model loading and checked again at the end.
Unexpected APIs or an out-of-range version produce a retained failure; there
is no installation, fallback, second load, OOM split, or compatibility retry.
The author's original requirements say Torch >=2.2 and Transformers >=4.55.
This runner independently admits released Torch 2.6..<3 and Transformers
4.55..<5 with its explicitly inspected safe-loader/generation APIs. These
chosen ranges are not observations of the cloud image or proof of the author's
original package versions.
The author's original full numeric environment is unknown. Published accuracy
and example-string matches are diagnostic comparisons, not completion gates.

Every public asset is fully authenticated before local-only tokenizer/model
loading. Ordinary files are checked by exact Git blob identity and length, and
also by SHA256 when supplied. The safetensors body uses its exact 988,097,824-byte
LFS SHA256; the pointer's Git blob is not a weight-body hash. The public model
cache stays outside the provider output tree. No Hugging Face token, remote
code, unsafe pickle loader, editor/API call, pip, or training is used.

## Exact restoration and retained state

Before any edit, all named parameters are hashed in their actual FP32 byte
representation. Only the original three selected 896-word slices are copied
for restoration. Each condition hashes the full parameter set after applying
the declared edit and checks that only the declared parameter names changed.
The unchanged author sparse-addition code and exact indices determine the
within-parameter writes. Registered model buffers are independently hashed,
including rotary frequencies and admitted finite integer/bool buffers.

After every cell, including an interrupted partial apply or evaluation, the
transaction attempts one direct copy of the original selected words and then
hashes every parameter and registered buffer again. It never subtracts the
delta: floating-point addition is not generally invertible. Parameter equality
and unchanged registered buffers are reported as separate predicates. Buffers
are not repaired. Unexpected off-target mutation, buffer mutation, failed
restoration, or failed retention stops all later cells. This verifies registered
parameters/buffers; it is not a claim to hash every dynamic Python object or KV
cache in the framework. There is no fresh model reload to hide contamination.

Two new public controls are planned, not run by this draft: exact key/value
addressing and rejection of wrong addresses; and FP32 non-invertibility with
copy restoration, partial-apply failure, evaluation failure, and detection of
an off-target mutation. They use no Torch or real model. They qualify the
reviewed small contract, not CUDA kernels or the author's numerical results.

## Work, budgets, and interpretation

One root-model pre/post hook counts admitted forward attempts and returns,
including failures. The maximum is 80 batches times 16 decoding steps = 1,280
root forward attempts. Token-element counts include padding; they are not GPU
FLOPs or milliseconds. Every returned batch is retained immediately. Per-batch
wall time is bracketed by CUDA synchronization, and per-cell CPU/wall includes
application, parameter hashes, evaluation, and restoration.

The worker's total 900-second wall envelope includes the public download stage.
The scientific runner receives that original monotonic start rather than a new
900-second allowance. Its cooperative body limits are 570 CPU seconds and 840
wall seconds; restoration checks may use 595 CPU seconds and 890 wall seconds.
The independent owner applies CPU 600/601 and wall 900 with cleanup allowance.
These are ceilings, not targets or a demonstrated capacity result. A 1 GB
download, FP32 loading, 41 whole-parameter hash passes, and the 80 generation
batches may exhaust them; such failure is retained without retry or reduction
of the declared cell set. Full parameter hashes move roughly 81 GB of FP32
bytes over the complete 41 passes; this cost is part of the experiment.

Source and setup work, download work, scientific self CPU/wall, waited child
CPU, and provider lifecycle observations are separate levels. Nested CPU totals
are not added twice. Synchronized wall time is not claimed as isolated GPU
active time. Output is bounded to 12 MiB for scientific files, and the provider
wrapper separately bounds and authenticates its own logs and manifest. Model
and tokenizer cache bytes never become output artifacts.

Completion requires every declared cell and restoration gate, complete raw
predictions, authenticated sources/inputs, and an independently observed clean
owner/provider terminal. Accuracy matching the paper is not required for honest
completion. Any result remains limited to this previously published case,
these wordings, this model/revision, and this fixed FP32 implementation.
