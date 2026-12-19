# Shared Encoder owner seam

The shared Encoder seam is intentionally placed before any Cell-specific head
or System2 policy.

One SharedEncoderOwnerV1 binds an immutable feature-space identity and generation.
For each input it invokes the concrete SharedEncoderDriver exactly once, then
returns one SharedFeatureBatchV1 containing an immutable Arc feature slice
and the accepted Cell ids. features_for_cell returns that same slice for every
Cell; it does not materialize a per-Cell feature vector.

The owner verifies:

- request encoder digest and generation;
- bounded Q24 input values and canonical input digest;
- nonempty, unique, bounded Cell ids;
- output request ID, generation, and encoder/input bindings;
- bounded output values and canonical feature digest.

The trait is an execution seam, not an execution claim. A production adapter
must perform the real Encoder forward and attest its output. A digest-only fake
must remain test-only and cannot be promoted as model evidence.

`from_runtime_config` derives a canonical feature-space identity from the
encoder, tokenizer, preprocessor, normalization and quantization digests plus
the declared feature width. All five digests must be nonzero, and width must
fit the existing bound. The concrete driver still receives and returns the
raw encoder artifact digest; the public owner and shared batch use the
composite identity. Per-Cell head, calibration and dynamics settings do not
change that shared coordinate identity. The explicit `new` constructor accepts
an opaque identity supplied by its caller; neither constructor authenticates
an artifact or grants permission to use it.

The batch also retains the request ID and generation. Its private sorted Cell
index preserves public input order and the original first-duplicate error
while returning the same immutable allocation for every admitted Cell.
`CellHeadV1` consumes this batch and keeps each Cell's parameters and uncertainty
threshold in its own immutable head; its output carries that Cell's action digest.

`bind_cell_evidence_v1` provides a diagnostic grouping of Cell output and the
local model runtime receipt, including calibrated/OOD measurements. The
Intelligence crate converts that record to a Group NDU observation. These
public records do not establish authenticity or model-use authority. The
receipt path remains separate from the shared feature artifact: reusing a
forward does not share Cell state, private replay, or optimizer state.

`MultimodalStemProjectionV1` is the deterministic input seam for the same
owner: modality-specific Q24 projectors emit one ordered vector plus an
explicit missing-modality mask, and source, manifest, and stem digests remain
available for a future evidence version. The stem does not execute the model;
its output is simply the one input vector supplied to the shared Encoder.
