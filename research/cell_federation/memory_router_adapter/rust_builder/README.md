# Rust-backed Memory builder: staged source implementation

This directory is new research source for the approved Memory-router
interface. It does not modify the frozen HCSN owners, original experiments,
or the Rust Memory mathematics. At this first source stage only wire.rs is
present. The executable, actual API event journal, caller, owner extension
and control protocol follow in separate reviewable changes. Nothing here
has yet executed a Memory model or qualified an adapter.

## Actual library dependency

The reference API is the complete codex-hepta-neuron source at
02690b6b74aa445ff540759b8cbbbbdf504adf5b, with memory_model.rs SHA-256
3db32f14bb2a8df435cf79b03166d29dcff135e96fe0b0a01ff8c561801fb04c.
Its public exports include MemoryCellArtifactV1, MemoryCellModelPortV1,
MemoryCellReadoutV1, MemoryCellHeadEditBoundV1 and both arithmetic/drive
profile constants. The builder must call that public API; it contains no
replacement implementation of the hidden-layer or head arithmetic.

NeuronRuntimeConfigV1, NeuronCalibrationProfileV1 and
NeuronResourceEnvelopeV1 are Clone/Eq structs without Serde derives.
wire.rs therefore spells every actual field with its real type and
constructs those real structs explicitly. It does not deserialize into an
invented stand-in or assume public configuration JSON support exists.

A separately materialized, complete pinned three-crate leaf will contain
the builder files under hepta-neuron/src/bin/hepta-memory-router-builder/.
The existing package already has serde/serde_json and the hepta-types
dependency. No source-library, dependency-version or lockfile modification
is required by these new wire types. The build recipe will verify every
copied source/dependency identity before compilation. An eventual rebase to
another Memory API source requires an explicit new source binding.

## Wire responsibilities

The request has an explicit Initial or Compare payload with unknown fields
denied. Compare carries the full active artifact/config/query endpoint,
actual retained active drive, and active-origin identity as well as the
candidate endpoint and explicit comparison scope. The caller must supply
the origin from its owned registry; a public request does not authenticate
those fields by itself.

The input contract is raw little-endian Q12 words, at most 512 coordinates,
each in [-4096,4096]. Both encoder and preprocessing identities equal the
digest of the exact QUERY_PROFILE constant. That constant describes this
actual decode, not natural-language trajectory encoding. The separate
projection profile names four real indices, clipping, rational bias pairs
and temperature one. It is not interchangeable with the port's drive
profile returned by head_edit_bound.

Other selected configuration fields are preserved exactly, including
calibration and resource metadata. Constructing the configuration alone
does not claim calibration, current permission or adopted runtime state.
The actual Memory port constructor still validates its manifest, model,
generation, head, artifact, dimensions and Q12 profile. The executable will
add real-head coverage, file bounds, mode checks and owned API calls.

## Subsequent implementation and execution gate

A bounded create-only event journal will record public API requests and
returns around the actual calls. It will distinguish explicit constructor
calls, head comparisons and raw readouts; internal work inside a constructor
will not be invented as separately observed calls. Incomplete requests or
failed journal publication retain uncertainty and cannot authorize owner
publication. Direct predict_q12 does not produce the execute runtime receipt.

The caller will hold the approved local authority guard across actual
Memory use. The independent owner will keep full active/pending/history
origins, exact CAS semantics, active-relative budget, canonical alias rules,
and conservative used-origin state lineage. Python may validate/project
returned integers, but may not substitute its own Memory prediction.

Before any model control, freeze complete executable/owner sources, exact
four-head fixtures, refusal/race cases, all API call ceilings and source
manifest for independent review. The completed nine-case arithmetic archive
does not count as this implementation's execution evidence.
