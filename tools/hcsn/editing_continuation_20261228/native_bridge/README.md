# Actual event-stem output to existing Rust consumers

This additive bridge connects a pinned Python HCSN event-body result to the
existing Rust projection, immutable cache, shared Encoder owner and CellHead
implementations. It does not implement the dense HCSN body in Rust or replace
the authoritative source/model/learning owners.

`Frame::decode` checks independently supplied expected bytes and context.
Frames retain exact Float32 bit patterns, model/source/profile identity,
session/generation, event interval, prior/final state commitments and full
hidden rows. `EventStemDriver::new` verifies those raw inputs internally; a
caller cannot bypass decoding by constructing a public intermediate Frame.

The complete old or edited ACT matrix is quantized and passed to the actual
`PinnedQ24ProjectionV1`, which computes every dense row with its existing
integer/ties-even implementation. Original Float32 projection bytes and the
resulting Q24 law both enter the binding. No feature slicing, clamping or
silent width expansion is performed.

The driver implements the real `SharedEncoderDriver`. The qualification calls
`SharedEncoderOwnerV1::encode_for_cells` once per selected output row and gives
the resulting shared allocation to two actual `CellHeadV1` instances. Their
explicit fixture rows echo/negate the four ACT features, with value 0 and
uncertainty 1. These auxiliary values are numeric transport fixtures, not
learned action quality or calibrated uncertainty. The original
`SharedStemQ24BufferV1` borrowed-request path is also invoked; its result retains
`AuthorityPosture::DENY_ALL`.

## Identity and arithmetic boundaries

The frame pin covers both input and output facts. The cache's complete-input
digest covers original Float32 inputs, the prior state, model/source/profile,
session/generation, interval, width and selected row. It excludes hidden outputs
and final state so conflicting outputs cannot acquire a new input identity.
This clarifies the protocol's whole-frame identity statement; there is no
change to its planned model execution or tolerances.

The existing SharedEncoder input digest separately hashes the explicit Q24
transport vector. Rounding that vector does not replace the lossless input
identity: request ID, frame pin and cache identity keep the original bits and
history bound. Float32-to-Q24 conversion uses exact Float32-to-Float64 expansion,
power-of-two scaling and nearest ties-even. Nonfinite or out-of-domain values
reject. Native results must match the independent arbitrary-precision Python
integer reference exactly and the saved actual Float32 ACT output within the
predeclared absolute tolerance `0.0002`.

| Actual interface | Limit used here |
|---|---|
| HCSN body input | 32 Float32 coordinates/event in [-1,1] |
| Bridge segment | 1..64 events; exact original bits retained |
| Existing pinned projection | Complete source width 1..1024; output width 1..512 |
| Existing cache / StemFeature buffer | At most 512 Q24 coordinates in [-8,8] |
| Existing SharedEncoder / light CellHead | Up to 4096 input features; CellHead action width at most 16 |
| This ACT integration | Four projected outputs; native fixture action width four |

The original 0.5B/1B event widths exceed this pinned projection's source limit.
They are not admitted by truncating their hidden representation. The adapter
consumes externally pinned immutable frames; final-use authority and physical
body execution remain the caller's responsibility. Existing task-BP and PFT
boundary handoff contracts are untouched, as are production routing and writer
recovery. A source pin is not a signature or permission.

## Prescribed qualification and build scope

The [protocol](PROTOCOL.json) precedes new body outputs. `produce.py` performs
one fresh tiny v2 session with a supplied ACT patch and separately exports the
already preserved 0.1B input/hidden/head evidence. The latter is explicitly
saved-evidence replay; it is not a fresh 0.1B body run. All failures and costs
remain in the new result directory.

The isolated Rust crate depends on the real `codex-hepta-neuron`,
`codex-hepta-infer-core` and `codex-hepta-types` sources. Remote CPU qualification
uses exact copies of their original sources/manifests plus a small generated
build workspace. That build capsule is not the complete production workspace
test suite. Formatting/build logs, dependency lockfile, source identities,
executable digest and actual qualification output are retained under
[native bridge evidence](../../../../research/hcsn_continuation_20261228/editing/native_bridge/).

No training-speed, semantic-quality or arbitrary retention conclusion follows
from this interface qualification.
