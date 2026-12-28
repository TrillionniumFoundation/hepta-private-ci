# Finite Memory-to-router adapter interface

Status: proposed interface, not an implemented adapter or a run authorization.
The first implementation is a bounded research owner for four existing HCSN
Cells and four selected real Memory heads. It preserves the current ideal
function, integer rounding, drift budgets, and state-update order. It uses a
new contract/version identity; existing owner files and native evidence stay
frozen. PROTOCOL.json lists fixed acceptance obligations before any later run.

## 1. Actual library operations and proposed operations

| Existing operation | What it actually supplies |
|---|---|
| MemoryCellArtifactV1::from_bytes | Bounded, immutable HMCELL3 tensors and complete artifact digest |
| digest / head_digest / input_dimension / hidden_width / output_bits | Distinct content/profile identities and real dimensions |
| MemoryCellModelPortV1::from_bytes | Artifact/manifest/selected-config binding checks |
| MemoryCellArtifactV1::head_edit_bound | Exact frozen-feature head comparison and both profile digests |
| MemoryCellModelPortV1::predict_q12 | Raw integer logits for an already encoded legal Q12 vector |
| NeuronModelPort::execute | Q24-to-Q12 conversion, clipped/padded drive, and ordinary runtime receipt |

The proposed first bridge uses predict_q12 after constructing a validated
MemoryCellModelPortV1. It obtains the real raw logits in one actual Memory
evaluation. It does not invent a LocalModelRuntimeReceiptV1 for that call:
that receipt belongs to execute. A future execute-based variant would either
bind its clipped drive directly or account for an additional raw evaluation.
No padded value is relabeled as a raw head. Construction, bound computation,
and evaluation costs have separate counters.

Proposed, not currently available, operations are:

    bind_initial_origin(artifact, manifest, selected, query, authority)
    build_proposal(active_snapshot, candidate_inputs, comparison_scope)
    stage_proposal(proposal, expected_snapshot, authority)
    advance_bound_version(expected_snapshot, ages, backend, authority)

The first two are a Rust-backed readout/bound builder with a strict finite
wire record. The last two are an explicit owner extension that carries the
record atomically. A Python-only reimplementation of the Rust numerical code
cannot be reported as actual Memory API interoperability.

## 2. Input and immutable origin record

The first fixture input profile is identity-i16le-q12.v1: raw query bytes are
the exact little-endian i16 encoded vector, with each word in [-4096,4096].
Its fixed encoder/preprocessor identities describe that operation. Equality
requires the actual bytes and dimensions, not only a caller-supplied digest.
This finite profile does not ingest natural-language agent trajectories.
A production encoder would require its own source-bound raw-to-vector path.

The builder owns or pins the following full immutable record:

| Field group | Required binding |
|---|---|
| Version identity | Schema, owner contract, model/config IDs and Memory generation |
| Artifact | Complete artifact bytes/digest, head digest, dimensions, true output_bits |
| Manifest | Exact manifest bytes/digest and selected config binding |
| Profiles | Actual Q12 profile digest, drive-profile digest, fixture input profile |
| Source | Manifest source_set_digest and the admitted source lineage reference |
| Query | Raw bytes/length/digest, encoded Q12 bytes/digest, encoder/preprocessor identities |
| Evaluation | Actual readout call identity, complete real logits, output digest, source/build identity |
| Projection | Indices exactly (0,1,2,3), four clipped Q24 integers, exact rational u |
| Router | Full resulting parameters, canonical gap tuple, fixed local-profile identity |

A source-set digest alone is not current authority. Digests are recomputed
over canonical bytes, with the corresponding bytes kept or held through an
immutable owned reference. Complete artifact digest and head digest are
checked separately. Check both head-bound profile fields against the actual
library constants. The public head-bound struct is never accepted as a
trusted external assertion without an owned call or its governed equivalent.

A candidate origin keeps its original evaluation identity and immutable
readout record. Replaying that same complete proposal may be idempotent.
Running the model again produces another recorded evaluation, even if the
function is identical; it cannot silently replace the pending provenance.
Current authority observations and phase timing are separate append-only
attempt records, not mutable fields in a frozen origin.

All control files remain bounded; artifact payloads use separate binary
attachments within MAX_MEMORY_CELL_ARTIFACT_BYTES. The first wire contract
caps raw query at 1024 bytes, exactly the current maximum 512 i16 inputs;
manifest at 32768 bytes; heads at 32; and hidden width at 1024. Numeric word
and length limits come from the actual library. Publication is create-only
with source binding, descriptor identity, and bounded readback as in the
existing evidence tools. A future adapter must not claim those helpers
are already wired into a new publication path.

## 3. Proposal construction and mode validation

Read and pin the complete active snapshot and its active Memory origin.
Compare against that artifact, never a pending candidate or a global newest
model. Construct a separately validated candidate port/artifact. Require both
real head counts >=4 and equal dimensions, encoder/preprocessor identities,
and the fixed input/arithmetic profile. Call active_artifact.head_edit_bound
on the candidate; preserve DimensionsDiffer and FeatureMapChanged failures.
This frozen-feature restriction applies to both modes in this finite family.

The mode is explicit:

| Mode | Preconditions and budget |
|---|---|
| uniform_same_query | Exact raw/encoded query and pipeline equality; own active-to-candidate head bound; kappa min(2,B/Q) <= nu_max |
| fixed_drive_pair | Use actual stored active u and newly returned candidate u; kappa max_i abs(Delta u_i) <= nu_max |

Uniform mode may reject an excessive bound before evaluating the candidate;
that path records zero candidate model calls. It must not fall back to fixed
mode. Every passing construction obtains one candidate predict_q12 readout,
validates every raw head count, and builds absolute biases (u_i/8,-u_i/8).
The active readout is reused from its original immutable record: no unreported
active reevaluation occurs. Fixed mode also computes the compatibility bound,
but cannot apply its same-query numerical value to changed input.

The proposal records the complete active version identity, origin identity,
mode, actual bound fields, integer units, full parameters, and both the mode
bound and full-map functional_drift. For this fixed profile the latter equals
kappa ||Delta u||_infinity. Both applicable inequalities must pass. A positive
mode upper bound does not override an unchanged canonical map.

Initial construction requires an actual validated four-head origin and a
fresh owner with the explicitly registered initial state. It is generation
zero construction, not rewarded edit work. The first implementation does not
attach invented Memory provenance to a legacy manual-bias state, migrate an
old owner, or treat a mathematical zero-drive anchor as a measured artifact.

## 4. Atomic owner and provenance invariants

A proposed BoundFunctionalVersion includes the existing full parameters,
generation, parent, and contract plus the immutable origin identity. The
owner stores the full record, not only a digest, and retains it with every
active, pending, and P-window map. Its identity schema differs from the old
FunctionalVersion; identity substitution in prior evidence is forbidden.

Stage holds the owner lock, checks poison and the exact expected snapshot,
and revalidates the complete active anchor after any out-of-lock model
evaluation. Stale evaluation cost is retained; the proposal is not silently
rebased. Apply THEORY.md's ordered alias rules. The exact pending replay
returns its existing identity, active-relative drift, and unchanged live
object. Any invalid/alias/over-budget proposal preserves the pending record.
Only a positive accepted change replaces pending parameters AND origin in
one publication.

Advance resolves logical version and each actually executed complete version
from the same locked snapshot and parameter ages. Bind each block's origin,
value/feature read times, integer inputs, and returned physical values in
the request/response journal. Cached u is frozen: advance does not evaluate
Memory again. An old parameter version must use its own origin, even if a
new active version has equal numerical values or newer authority.

The owner publishes state, clock, logical active version, histories, origin
references, and used-origin lineage together, once. Backend or validation
failure after opening the transition preserves the old values and records
poison; no partial batch and no fallback to a different version are allowed.
Stage/build failure before an advance records the refusal and costs while
leaving the owner unchanged. Audit records are distinct from the live state.

For finite retention, keep a conservative set of every origin actually used
by the owner, including inherited read-state influence; do not prune that
set merely because a map leaves the P-window. Record executed origin IDs
per successful block and the previous lineage in each atomic publication.
The proposed first acceptance harness has at most 16 distinct origins and
16 transitions per owner. Reaching the cap refuses further work, rather
than discarding provenance. This cap is not a scalable production design.

## 5. Authority boundary and refusal semantics

The actual Memory port has no revocation-epoch/lease input and no authority
ticket spanning build, stage, dispatch, and publication. Its immutable runtime
receipt and source_set_digest bind content. They cannot supply those missing
checks. The unrelated terminal-policy backend's current ledger checks do not
make a Memory-router authority integration exist.

The finite interface therefore requires an explicit host authority provider.
At build it checks the actual candidate evaluation source. At stage it
checks active, pending/replayed, and candidate origins as applicable. At
advance it checks the logical version to be published, the versions actually
executed, and the retained used-origin lineage. It records the checked IDs,
phase, source-cut/authority observation, and outcome. Checking only the
candidate, only the current active version, or only a global current model
fails this contract.

For the finite controlled harness only, the authority registry is owned by
the same process and synchronized with a shared guard. Lock order is owner
then registry; registry writers never acquire the owner lock. The guard
covers the final checks through owner publication, so a local revocation
linearizes before or after that publication. A denied execution check poisons
the opened transition, retaining the exact old state and histories and all
actual prefixes. A denied stage leaves the live object unchanged.

This is a proposed local coordination contract, not a discovered production
lease API or an instantaneous distributed-revocation guarantee. If a real
host cannot supply that boundary, production adoption remains blocked even
when all numerical tests pass. Ineligibility of previously used sources also
blocks further operation; reset, forgetting, and recovery are separate work.
No automatic unpoisoning or provenance-only rebind is part of this profile.

## 6. Finite acceptance and honest accounting

PROTOCOL.json fixes proof/control cases before implementation. The first
gate is exact arithmetic and policy/provenance controls with no HIA/Cell
trajectory. A later Rust bridge gate must actually call the pinned public API
on valid four-head artifacts and verify every returned field and refusal.
Source and execution receipts will be distinct; no API call is inferred
merely from a hand-calculated matching bound.

Count artifact/port constructions, head comparisons, initial/candidate
predict attempts and returns, pending replays, refusals, owner publications,
and failed/incomplete phases separately. If an internal attempt fails before
a precise count is observable, record its unknown remainder. Record build,
evaluation, serialization, validation, authority, owner-lock, and journal
costs with their scopes; do not add overlapping durations or count reused
active outputs as newly executed work.

This document authorizes no new native experiment. Once the bridge and owner
are implemented, their complete diff, fixed input cases, expected calls, and
source manifest must be frozen for independent review before a distinct run.
The completed 518-call HCSN process evidence is not evidence for this adapter.
