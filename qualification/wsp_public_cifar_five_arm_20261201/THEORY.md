# One fixed public CIFAR-10 replay from saved weights

Status: DRAFT / NOT_RUN. This is a new evaluation, not a repetition of the
completed weight-only arithmetic. No CIFAR bytes, model forward, calibration,
optimizer or provider call has been requested while preparing these sources.

## Question and fixed endpoints

The question is descriptive: what test predictions do the five prespecified
weight sets produce under one common execution of the author's NumPy network?
The order is FP32, RTN, P2_STORED, DET_CONV, DET_CONV_FC. All use the same original
10,000 test examples in their original order. The four quantized arms use the
already-returned native F32 dequantized words from the completed PTQ audit;
the FP32 arm uses that audit's original decoded folded weights. No new rounding,
edit, dequantization, response selection or weight fitting is allowed.

The completed predecessor is local identity
wsp-public-ptq-weight-only-local-4cbd-v1, source 2833abd746ee85fedb0506e6064891e22673d7d0,
evidence 58cc4f5c5d0c055fdf6802bd9e8a68d1369e338f. Its full packet is
2692208 bytes / fc491db3ff268187b105534f975375ad236b219a87b1f7d41c937c8096cda082.
The new endpoint package contains five complete, unchanged original journal
records and their source/whole-byte lineage manifest. The 50 tensor payloads are
only reconstructed as immutable np.frombuffer views, never numerically converted.
There are 20,280 weight words and 114 bias words per arm.

All shared biases are checked against FP32. P2_STORED and DET_CONV preserve the
original RTN FC words; DET_CONV_FC includes the already-completed FC adjustment.
Every arm is protected before and after every evaluation. A failed universal
linear contraction diagnostic in the predecessor does not remove any arm and is
not a classification prediction.

## Original functions and the exact work counted

The author source is urbste/weight-space-programming-ptq at
6d5f1385a22b5f61395f4fe7a9d39f48405a6dd8, MIT. All three complete source files
are pinned before AST extraction. The original function AST bodies are unchanged:

- quant.py: conv3x3, relu, maxpool2, forward_folded;
- data.py: _load_batches and normalize, with the original MEAN, STD and CLASSES;
- evaluate.py: predict.

Only names=["test_batch"] is passed to _load_batches. Its one open is bound to
BytesIO of the already-authenticated file, so pickle does not reopen an
unauthenticated path. This changes only the byte-transport binding. The F32
concatenate/reshape/division by 255.0 and normalization operations remain the
original ones. The original load_raw/load_eval are not called: loading the
unneeded 50,000 training examples or 5,000 validation examples is excluded.

The batch size is 500. The original predict body calls the original network
20 times, uses ndarray.argmax(1), and concatenates in test order. A thin wrapper
records the complete returned 500x10 logits before validation or later budget
failure and before the original argmax. A conv wrapper only counts attempts and
returns. No arithmetic implementation is replaced. Thus complete execution
requires exactly 5 predict calls, 100 full forwards, 400 convolution calls and
50,000 returned labels. The completed full forwards imply 100 FC evaluations by
the pinned source. Internal BLAS instructions/flops and all intermediate tensors
are not claimed as observed or retained.

There is no additional timing benchmark, control forward, validation pass, PPL
measurement, alternate seed, batch size, backend or endpoint. The 50,000
predictions are five repeated measurements on the same 10,000 examples, not
50,000 independent observations.

## Public data authentication and its limit

The exact official torchvision source named in PROTOCOL.json declares the URL
and archive/test MD5 values. No authoritative pre-known SHA256 or byte extent is
invented. One separately owned anonymous HTTPS request is proposed, without
credentials, redirects, retries or mirrors. It records the observed full SHA256
and byte extent after satisfying the published whole-archive MD5; then only the
fixed regular test member is copied and checked against its published MD5.
Archive traversal, duplicate names and links are rejected. Training members may
be decompressed as opaque bytes while walking the tar but are never unpickled.

The scientific body independently checks the test member's MD5, observed SHA256
receipt linkage, and all six endpoint files before importing NumPy. The original
CIFAR pickle is trusted only through this predeclared public artifact contract;
this is not a general safe loader for arbitrary pickle content. SHA256 records
the exact observed version, while the independent publication identity here is
the original HTTPS/MD5 contract. The whole archive and test file remain in an
outside-output cache; full labels, input identities and normalization hash are
exported. A data-transfer failure leaves its real partial and stops before any
model call.

## Numeric scope

This preserves author NumPy source order, einsum optimize=True, convolution
layout, max-pool, mean, matrix multiplication and lowest-index argmax tie rule.
It does not establish the author's hardware word parity. The completed weight
endpoints are fixed regardless of the later runtime. The first actual NumPy 2.x
version, Python/executable, extension, CPU feature/build configuration, error
policy, affinity and thread variables are captured before any model call and
again afterwards. A single declared CPU and four pool variables equal to one
are required. No package installation, backend replacement or profile search is
allowed. The original author forward is CPU NumPy; assigning a GPU would not
make this a CUDA implementation.

## Descriptive outputs and conservative failure semantics

Per arm, retain all 10,000 predicted labels, 20 logits frames, exact integer
correct/10,000, ten per-class correct/1,000 counts, and the author's decimal
display formula. After all five arms complete, record paired corrections and
disagreements relative to same-job FP32 and RTN. No significance test or
accuracy-based gate selects an arm. Published author accuracy is a reference
claim, never a success threshold.

The journal distinguishes returned work from fsynced records. On a model,
serialization, validation or budget failure, keep the complete durable prefix
and actual counters, report FAILED, and stop. No retry or new identity is implied.
COMPLETE requires the full fixed census plus unchanged endpoint words, original
records, normalized images, labels, sources and observed runtime. External
waited termination, cleanup, complete archive and whole-budget checks remain
separate owner gates.

## Budget and comparison limits

The science child is capped at 480 CPU / 600 wall seconds, hard CPU pair 480/485,
8 GiB address space and 32 MiB file size. The journal cap is 24 MiB with 8 MiB
result reserve. The proposed scientific owner whole ceiling is 510 CPU / 660
wall, including setup, loading, cleanup and export. A separately measured
transfer is capped at 60 CPU / 300 cooperative wall, with a proposed whole
70 CPU / 330 wall ceiling. No transfer allowance increases science time.
These are pre-execution ceilings, not measured performance guarantees.

P2 is an existing author's stored response, not a newly successful writer.
The deterministic endpoints consumed weights but no images in the completed
audit. A later AdaRound baseline would use 1,024 calibration images and 50,000
gradient steps; its information and compute differ and are reported separately.
This public test replay cannot establish blind editor capability, all-input
contraction, optimal quantization, or Hepta Q/NDU quality or adoption.
