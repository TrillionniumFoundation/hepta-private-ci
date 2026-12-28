# Addendum: binding the router gain to the actual memory head-edit API

## Frozen implementation

This addendum uses the root integration commit
`02690b6b74aa445ff540759b8cbbbbdf504adf5b` and the complete file
`codex-rs/hepta-neuron/src/memory_model.rs`, SHA-256
`3db32f14bb2a8df435cf79b03166d29dcff135e96fe0b0a01ff8c561801fb04c`.
The Git object and working file were read without modification. A copy is
included in the source archive and the exact binding is in source-bindings.jsonl.

`MEMORY_ROUTER_GAIN.md` is the unchanged V1 document, SHA-256
`7f50e4ff3f2151cf99f4656f4cb5bcb1cb0f6283be174a2a8e59b5800c65962b`.
Its derivation, domain, active-anchor rules and numerical constants are unchanged.
This addendum replaces only its deliberately abstract reference to a future
head-bound API with the actual implemented names and semantics.

## Exact API and refusal conditions

The method is

\[
 \texttt{MemoryCellArtifactV1::head\_edit\_bound(
 \&self,\ candidate:\ \&Self)}
 \;\to\;
 \texttt{Result<MemoryCellHeadEditBoundV1, MemoryCellHeadEditErrorV1>}.
\]

It is implemented at source lines 184–230. The receiver is the source artifact;
the argument is the candidate artifact. The method compares immutable bytes
and computes a bound. It neither edits weights nor trains or executes a model.

It returns `MemoryCellHeadEditErrorV1::DimensionsDiffer` when any of input
dimension, hidden width or real output-bit count differ. It returns
`MemoryCellHeadEditErrorV1::FeatureMapChanged` when any word of the first-layer
matrix, including that layer's bias row, changes. A router adapter must
preserve these failures; it cannot replace them with a zero bound or a
candidate-only computation.

On success, the returned `MemoryCellHeadEditBoundV1` has these public fields:

| Field | Actual meaning |
|---|---|
| source_weights_digest | Digest of the complete source artifact bytes |
| candidate_weights_digest | Digest of the complete candidate artifact bytes |
| quantization_digest | `Digest32::of_bytes(MEMORY_CELL_Q12_PROFILE_V1)` |
| drive_profile_digest | `Digest32::of_bytes(MEMORY_CELL_DRIVE_PROFILE_V1)` |
| raw_logit_delta_bound_q24 | One integer bound per real output head |
| drive_delta_bound_q24 | Port-clipped bounds, extended with zero bounds for padding |

`drive_profile_digest` is a field of the returned bound, not a method.
The drive profile is separate from the Q12 arithmetic profile. The source
constant explicitly binds raw int64 logits, clipping to
[-134217728,134217728], width=max(output_bits,5), zero padding and zero
prediction. The source uses `MAX_DRIVE_Q24 = 8 * Q24` and
`MIN_DRIVE_WIDTH = 5` for both the bound and actual port semantics.

These fields are data, not an authenticated adoption decision. A future
adapter should recompute the bound from its two already validated artifacts
or otherwise validate the original bound through its governed owner. Merely
receiving a constructible public struct is not evidence of those computations.

## Units and composition with the router

For each real head i, the implementation computes exactly

\[
 B_i =
 \texttt{raw\_logit\_delta\_bound\_q24[i]}
 =4096\sum_{h=0}^{H}|\Delta W_{hi}|.
\]

The hidden bias row is included. This is already an integer Q24-logit bound:
do not multiply by 4096 a second time or interpret it as a unit-scale real.
At the maximum supported dimensions the integer expression remains within i64.
It is uniform for the same already encoded legal Q12 input at both endpoints.

The port-drive vector is clipped to [-8Q,8Q], so its bound is

\[
 D_i =
 \texttt{drive\_delta\_bound\_q24[i]}
 =\min(B_i,16Q)
\]

for real heads; padded coordinates receive zero. The proposed router adapter
clips that actual port drive once more to [-Q,Q] and divides by Q. Therefore

\[
 |\Delta u_i|
 \le \frac{\min(D_i,2Q)}{Q}
 =\frac{\min(B_i,2Q)}{Q}.
\]

For the four declared real head indices I, define
\(B=\max_{i\in I} B_i\). V1's independent-aged-vector proof yields

\[
 \sup_{v,f,x}
 \|G_{u^{candidate}(x)}(v,f)-G_{u^{active}(x)}(v,f)\|_\infty
 \le \frac3{64}\min(2,B/Q).
\]

The x argument is common to the active and candidate memory artifacts;
v and f are independently chosen in [0,1]^8. All original support,
temperature, feature and local-coefficient restrictions remain required.

The sufficient serial and atomic-batch raw-logit bounds remain respectively
B <= 91021 and B <= 136532. Using this API's 4096-times-column-l1 expression,
integer head column edits of at most 22 and 33 are sufficient. These are
worst-case sufficient bounds, not a new learning optimizer or a guarantee
that any proposed edit will have positive utility.

## Mandatory real-head and identity checks

The actual source still reports `output_width() = output_bits.max(5)`.
At execute, its `drive_q24` is resized with zeros and its separate
`prediction_q24` remains zero. The new bound also pads
`drive_delta_bound_q24`. Those zero bounds certify unchanged padding,
not learned outputs.

Before selecting indices 0–3, require the artifact's `output_bits() >= 4`,
and verify that the raw bound vector has that real-head count. Each selected
index must be below the real count in BOTH artifacts. A wide port vector,
a zero padded bound, or a zero prediction vector does not satisfy coverage.

Bind `source_weights_digest` to the active memory artifact and
`candidate_weights_digest` to the proposed artifact. These are complete
artifact digests; `MemoryCellArtifactV1::head_digest()` is a separate
domain/profile-bound identifier and is not interchangeable with them.
Check both returned profile digests with the source's own Digest32::of_bytes
calls and the exact declared profile constants.

The existing port manifest validation still binds selected model/generation,
artifact, head, encoder, preprocessing, source set, dimensions and Q12 profile.
The new head comparison does not itself bind manifest, query, current source
cut, authority, or a training decision. Those remain caller/owner obligations.
The current LocalModelRuntimeReceiptV1 has its ordinary quantization identity;
the added bound's drive-profile field must be explicitly carried by the
adapter's own provenance rather than presumed to be an added runtime field.

For a comparison through `NeuronModelPort::execute`, require the same
already encoded Q24 feature vector and the same Q24-to-Q12 rule at both
endpoints, or independently establish equality of the actual Q12 vectors.
The same-input theorem cannot justify simultaneous query or encoder changes.

## Active owner handoff and remaining implementation

A real integration would use these existing operations in this order:

1. Read the governed active router snapshot and its bound active memory artifact.
2. Validate the candidate memory artifact, real-head coverage, source freshness
   and the actual request/input identity.
3. Call active_artifact.head_edit_bound(&candidate_artifact), verify its endpoint
   and profile fields, and compute the complete-map drift upper bound.
4. Construct the full proposed router parameters with exact absolute bias pairs
   (u_i/8,-u_i/8), preserving the declared base family.
5. Submit through the existing owner's compare-and-swap stage against that same
   active snapshot. Reject stale snapshots and excessive full-map drift.
6. Keep the drive and provenance immutable for the version. Preserve the existing
   completed-transition activation, parameter-age history and failure semantics.

The actual method call in step 3 supplies a usable certificate. Steps 1–6
still need the adapter, provenance binding and production consumer connection;
this document does not claim that they have been implemented. A changed query
can be admitted only using an applicable separate certificate, such as an
exact comparison of two fixed drive vectors and the existing full-map gate.

No source file, memory weight, model authority, router version or runtime
state was changed for this addendum. No Rust, native or model experiment was
run. The root's existing API test evidence is separate; this document adds
source-bound composition, not a second claim of those test executions.
