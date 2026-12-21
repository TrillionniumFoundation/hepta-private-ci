# Source-to-row integration audit — 2026-12-21

## Status and inspected baseline

This is a source audit of the existing capture, Memory Replay, numerical ridge and
artifact-owner paths. It records a remaining implementation gap and a concrete
next integration test. **The proposed source-to-row adapter is not implemented by
this document. No Rust changes or Rust test execution were performed for this
audit.**

Inspected repository: `TrillionniumFoundation/hepta-private-ci`.

Fixed source commit:

`69be5a4083944f4bed5c1cc6077933b006afd23b`

All production-source and test references below refer to that commit, not to a
moving branch. The working-tree `experiments/trace_useful_learning_v2/THEORY.md`
was also read; its source-to-row relation is explicitly a proposed contract.

The source was inspected read-only from
`/tmp/hepta-trace-d01ae8c518bc`. The root `AGENTS.md` was read. No applicable
nested `AGENTS.md` was found in the inspected working tree. This document is
being preserved in the existing repository recovery payload because the cloud
execution environment subsequently went offline.

## Executive finding

The repository has real capture, Memory Replay, numerical ridge, and durable
artifact-owner components. **It does not yet have the production adapter that
turns an actual owner-admitted source record into a versioned feature/target row,
retains that row's source membership, and carries the relation through ridge
publication, cold loading, and current use.**

This is a specific integration gap, not a claim that all existing components are
stubs or that the numerical API is defective.

A cross-check against the fixed commit searched for
`HeadTrainingRowV1`, `HeadStatisticsV1`, and `CellHeadRidgeLearnerV1` in:

- `codex-rs/hepta-agentd`
- `codex-rs/hepta-memory`
- `codex-rs/hepta-infer-core`
- `codex-rs/hepta-infer-worker-host`
- `codex-rs/hepta-intelligence`

There were no calls to those types in the first four crates. The intelligence
crate contained the ridge artifact helper and tests that directly construct
numerical rows. The existing Memory Replay training host currently fits a
`TabularOperatorArtifactV1`, not a `CellHeadRidgeLearnerV1`.

## 1. Actual capture paths

### 1.1 Physical App Server turn observations

Source:
[`native_turn_capture.rs`](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/69be5a4083944f4bed5c1cc6077933b006afd23b/codex-rs/hepta-infer-worker-host/src/native_turn_capture.rs)

Relevant definitions:

- `NativeObservedTurnV1`, around line 40.
- `NativeTurnObservationOwnerV1::get`, around line 152.
- `NativeTurnObservationOwnerV1::take`, around line 161.
- `NativeTurnObservationOwnerV1::publish`, around line 174.

`NativeObservedTurnV1` has private construction and retains the actual owner,
generation, operation binding, request bytes, terminal bytes and accumulated
output bytes. Publication runs on the live native path after the original durable
settlement. It checks owner, request, turn, model and terminal correspondence and
bounds retained payloads.

The object does not grant Replay permission. A completed transport observation
does not establish teacher correctness, complete tool/token trajectories or
permission for a later training purpose.

A full `codex-rs` search for `NativeObservedTurnV1` found its definition, internal
storage/construction and the export in `native_app_server.rs`. It found no
Memory-admission or numerical-row consumer.

### 1.2 Native terminal capture into the existing learning ledger

Source:
[`native_terminal_capture.rs`](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/69be5a4083944f4bed5c1cc6077933b006afd23b/codex-rs/hepta-agentd/src/native_terminal_capture.rs)

Relevant functions:

- `SharedTerminalRuntimeOwnerV1::prepare_native_terminal`, line 36.
- `SharedTerminalRuntimeOwnerV1::commit_native_terminal`, line 62.
- `require_original_decision`, line 166.
- `bind_current_source`, line 190.

This path reads a current Memory Replay source, ties it to the original durable
Decision and native run, and commits an authenticated Observer Outcome through
the existing ledger. It preserves a known durable append if source access changes
after the commit. Its before/after source checks are not represented as a global
cross-store transaction.

This is a real ledger path, but its output is an Outcome record, not a contextual
feature/target row.

The actual-driver test deliberately preserves censored outcomes:
`NativeRunOutput::succeeded()` does not become a positive numerical label.
A captured successful transport can have `outcome.value == None`.

## 2. Existing Replay ownership and source-relation checks

### 2.1 Memory owner

Source:
[`shared_experience.rs`](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/69be5a4083944f4bed5c1cc6077933b006afd23b/codex-rs/hepta-memory/src/shared_experience.rs)

Relevant API:

- `SharedExperiencePurposeV1::Replay { parameter_scope, artifact_consumer }`,
  line 29.
- `SharedExperienceUseV1`, line 69; fields are private.
- `CognitiveStore::grant_shared_experience`, line 181.
- `CognitiveStore::read_shared_experience`, line 274.
- `CognitiveStore::revalidate_shared_experience`, line 353.
- `CognitiveStore::revoke_shared_experience`, line 376.

The owner-backed read checks the actual policy head, consumer and workspace,
purpose, parameter target, expiry, current Memory revision and content in a
coherent database transaction. Revalidation reads again and compares the complete
receipt. Revocation appends a durable successor; it does not claim parameter
unlearning.

A cloned `SharedExperienceUseV1` is not a live grant. Its time-window check cannot
discover a later revocation or changed revision. The production consumer must
return to the actual owner.

### 2.2 The existing host already composes Memory and ledger ownership

Sources:

- [`shared_terminal_cell.rs`](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/69be5a4083944f4bed5c1cc6077933b006afd23b/codex-rs/hepta-agentd/src/shared_terminal_cell.rs)
- [`shared_terminal_bound_training.rs`](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/69be5a4083944f4bed5c1cc6077933b006afd23b/codex-rs/hepta-agentd/src/shared_terminal_bound_training.rs)

Relevant functions:

- `AgentdSharedReplayHostV1::train`, line 203 in `shared_terminal_cell.rs`.
- `AgentdSharedReplayHostV1::read_source`, line 217.
- `AgentdSharedReplayHostV1::revalidate_with_ledger_check`, line 526.
- `AgentdSharedReplayHostV1::train_bound`, line 95 in
  `shared_terminal_bound_training.rs`.
- `AgentdSharedReplayHostV1::fit_bound_from_source`, line 111.

The bound path:

1. Reads the current Replay use from the real Memory owner.
2. Reads the frozen dataset records from the existing `LedgerWriter`.
3. Checks the signed Decision/source relation.
4. Fits the bounded terminal operator.
5. Revalidates source and ledger before returning the candidate.

It currently produces `TabularOperatorArtifactV1`. There is no corresponding
source-bound ridge-row producer.

### 2.3 Decision/source bindings should be reused, not replaced by a Boolean

Source:
[`shared_terminal_source_binding.rs`](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/69be5a4083944f4bed5c1cc6077933b006afd23b/codex-rs/hepta-agentd/src/shared_terminal_source_binding.rs)

Relevant functions:

- `DecisionReplayBindingV1::for_decision`, line 66.
- `verify_decision_replay_bindings_v1`, line 161.

The verifier checks the exact frozen record membership and one complete relation
for each authenticated Decision. It retains the original Decision support and
Memory source support separately. It binds owner, policy revision, consumer,
workspace, parameter scope and artifact consumer, and checks the original
Generator's identity through the existing verifier.

Missing, duplicate, extra and substituted relations are rejected. The pure
verifier does not refresh a cloned Memory receipt. The host must supply current
owner-read source material and records from the same ledger, and repeat those
checks at later use boundaries.

These are existing ownership mechanisms. A new `authorized: true` field or a
second permission registry would add no equivalent evidence.

## 3. Numerical ridge boundary

### 3.1 The row type does not represent provenance or permission

Source:
[`head_learning_contract.rs`](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/69be5a4083944f4bed5c1cc6077933b006afd23b/codex-rs/hepta-neuron/src/head_learning_contract.rs)

Relevant API:

- `HeadTrainingRowV1`, around line 103.
- `HeadStatisticsV1::from_rows`, line 121.
- `HeadStatisticsV1::snapshot_binding`, around line 187.

A row contains only:

- `sample_id`
- `features_q24`
- `targets_q24`

The constructor checks contract validity, dimensions, bounded numerical values,
duplicate sample IDs and exact integer moments. The snapshot binds the numerical
contract, sample identities, Gram matrix and RHS.

This does not establish where the sample identity came from, which source bytes
produced the features, or who admitted the target for a particular training use.
The source comments state that boundary explicitly.

### 3.2 The learner binds actual numerical inputs but delegates source checks

Source:
[`cell_ridge_update.rs`](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/69be5a4083944f4bed5c1cc6077933b006afd23b/codex-rs/hepta-neuron/src/cell_ridge_update.rs)

Relevant functions:

- `CellHeadRidgeLearnerV1::new`, around line 80.
- `CellHeadRidgeLearnerV1::propose_measured`, around line 189.
- `CellHeadRidgeLearnerV1::readback`.

The learner binds the actual prior, Cell definition, normalization, action order,
objective, prior identity, immutable numerical snapshot and budget. Its
documentation requires host source-permission revalidation before and after
fitting.

Source:
[`cell_update.rs`](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/69be5a4083944f4bed5c1cc6077933b006afd23b/codex-rs/hepta-neuron/src/cell_update.rs)

`propose_cell_update`, line 75, checks the Cell state owner's frontier before and
after the proposal. That check detects a changed Cell frontier. It is not a
Memory Replay receipt and does not, by itself, prove that each row belongs to the
frontier.

The mathematical API accepting externally supplied rows is an explicit
responsibility boundary. The appropriate fix is the missing production host
adapter, not an invented permission check inside every numerical function.

## 4. Actual artifact owner and the remaining source-membership gap

Source:
[`cell_ridge_artifact.rs`](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/69be5a4083944f4bed5c1cc6077933b006afd23b/codex-rs/hepta-intelligence/src/cell_ridge_artifact.rs)

Relevant functions:

- `CellRidgeArtifactV1::from_learner`, line 135.
- `publish_cell_ridge_artifact_v1`, line 200.
- `load_cell_ridge_artifact_v1`, line 254.
- `LoadedCellRidgeArtifactV1::with_head`, line 346.
- `validate_request`, line 389.
- `validate_parent`, line 448.

The existing helper checks the actual prior bytes/generation and complete parent
V2 manifest, publishes through `LearningArtifactOwnerService`, cold-loads real
published bytes, and checks current parent/registry/withdrawal state. A failed
current-use check closes the consumer. Exact historical publication retries
remain distinct from fresh permission to execute.

The new-source limitation is precise:

`CellRidgeArtifactPinV1::source_dataset_digests()` returns the sorted, deduplicated
union of the parent's declared source datasets and `update.dataset_digest`.

For this learner, `update.dataset_digest` is the **numerical moment-snapshot
digest**. There is no owner-backed mapping from that digest to every raw source
used by each feature/target row.

Moreover, `validate_request` requires the manifest source list to equal that
exact set. A caller cannot fix this by casually appending an extra raw source ID
to a publication request: the helper rejects the changed binding.

The source relation therefore needs a coherent implementation: either retain
explicit source dependencies in the artifact binding, or have the existing
dataset owner resolve an immutable numerical dataset to its complete member
sources and propagate currentness/withdrawal through that relation. Merely adding
another opaque digest does not close the gap. Parent lineage and the current V2
limit of 64 distinct source dataset inputs must remain enforced.

## 5. Existing positive and negative coverage

These tests were source-inspected. They were not rerun during this audit.

| Test | Existing coverage | Limit of that coverage |
| --- | --- | --- |
| `hepta-neuron/src/cell_ridge_update_tests.rs::actual_owner_path_fits_known_head_and_reconciles_exact_retry` | Actual Cell owner, numerical fitting, exact retries, stale-frontier rejection | No raw-source Replay admission |
| Same file, `numeric_snapshot_pins_samples_moments_and_contract_independent_of_shards` | Sample/moment/contract binding and shard-independent numerical snapshots | No proof that a sample ID is the underlying source identity |
| Same file, `frozen_inputs_and_resource_reservations_reject_before_candidate_readback` | Frozen numerical semantics and bounded resource rejection | No feature/target producer |
| `hepta-intelligence/src/cell_ridge_artifact_tests.rs::fitted_candidate_uses_real_owner_retry_and_cold_payload_readback` | Actual publication, cold restart, byte recovery, inherited parent sources, withdrawal and historical ACK | Raw Memory grant withdrawal is not mapped to the numerical snapshot |
| Same file, `prepared_owner_transaction_resumes_exact_candidate_after_restart` | Existing durable publication transaction recovery | No source-to-row integration |
| Same file, `parent_generation_bytes_and_provenance_must_match_actual_registered_parent` | Actual parent identity, generation, bytes and provenance checks | No raw row membership |
| `hepta-agentd/tests/decision_replay_binding.rs` | Actual Memory/ledger owners; exact purpose, revision, consumer and relation membership; missing/duplicate/substituted relation rejection | No ridge row producer |
| `hepta-agentd/tests/support/decision_replay_training.rs::bound_training_binds_full_relation_and_retains_ack_after_relation_expiry` | Source relation to terminal training, publication/load/use; expired relation rejection while preserving historical ACK | Fits the terminal operator rather than the ridge head |
| `hepta-agentd/tests/terminal_cell_owner.rs::clean_agent_recall_replay_training_load_and_source_withdrawal` | Real owner Recall/Replay separation, terminal training/publication and later source changes | No contextual ridge rows |
| `hepta-agentd/tests/native_terminal_capture_driver.rs::actual_driver_captures_censored_evidence_and_recovers_cancelled_reply` | Public daemon/config and actual App Server driver path; cancellation/recovery without rerunning the teacher | Qualification provider fixture; no external-user training authorization or useful-model claim |
| `hepta-agentd/tests/native_terminal_capture_durable_driver.rs::actual_driver_journals_before_observer_and_cold_recovery_never_resubmits_or_appends` | Durable capture order, cold recovery and idempotence | No contextual ridge integration |

The ridge artifact fixture directly constructs numerical rows:
`cell_ridge_artifact_tests.rs::fitted_artifact_with_parent_sources`, lines 67–81.
That is appropriate for its existing test boundary. Adding another test that
handwrites rows and publishes an artifact would largely repeat existing coverage
and would not establish source-to-row integration.

## 6. Smallest coherent implementation proposal — NOT IMPLEMENTED

Use the existing `AgentdSharedReplayHostV1` and existing source, ledger and
artifact owners. The initial scope should be bounded:

- One actual Memory source revision.
- One frozen ledger dataset.
- One explicit, versioned feature/target producer.
- One immutable numerical snapshot and one ridge candidate.

Unimplemented multi-source, arbitrary-tokenizer or arbitrary-teacher formats
should reject rather than silently acquire generic support.

### 6.1 Inputs are obtained by the host

The new ridge-training entry should take the policy ID, existing ledger/dataset
and original Generator relations. It should call the existing owner methods to
read and validate source bytes and records.

It should not accept caller-assembled rows plus a Boolean authorization flag.

### 6.2 Feature and target construction has actual semantics

The producer must run on admitted bytes and bind:

- Actual source owner, immutable record/revision identity and membership.
- Encoder/tokenizer/preprocessing and normalization versions.
- Feature schema and target schema.
- Action ordering and label-production version.
- The actual resulting numerical row.

A narrow target could be imitation of an authenticated Decision's selected
action. That must be described as that target. It is not equivalent to imitating
a complete teacher reasoning trace or learning from independent outcome rewards.

`AuthenticatedDecisionRecordV2` has the selected candidate but does not carry a
complete contextual feature vector. A real source-byte encoder is still needed.
If the desired label is instead derived from a teacher's textual output, its
specific capture/label-production relation must be implemented and validated;
the existing selected-action field must not be relabeled as that evidence.

### 6.3 Numerical snapshots retain complete source membership

A bounded admission manifest should associate each row with the exact sources
used for both its features and target, as well as the producer versions.
Repacking or repartitioning a source must preserve its underlying identity.
Changing a shard filename, machine or policy renewal must not manufacture a
second independent source observation.

The artifact dependency relation must retain the verified parent's sources plus
all sources actually used by the new rows. If a dataset identifier represents
that union, the existing dataset owner must resolve and maintain the membership.
The current numerical snapshot hash cannot silently substitute for that owner
relation.

### 6.4 Currentness is rechecked at actual consumption boundaries

Follow the existing host's before/after pattern for:

- Fitting.
- Publication.
- Cold loading.
- Current use.

Use the actual Memory and ledger owners, and the existing
`LearningArtifactOwnerService`. Do not create a parallel permission or
publication owner. Preserve the established rule that Memory awaits happen
outside synchronous ledger mutexes.

Historical publication acknowledgement is not permission to run a candidate
after source withdrawal. Later source changes must fail fresh admission or
invalidate the candidate through the existing owner path.

This stage requires a production adapter and integration tests. It cannot be
closed by documentation or by a test that omits the missing entrypoint.

### 6.5 Inherited Replay sources and a bounded first implementation

A current check of only the newest source is insufficient for repeated training.
The prior may already contain contributions from older Memory sources. Their
artifact dataset identifiers do not retain the complete owner-read Replay
receipts, purposes, consumer bindings and revisions needed to revalidate those
grants.

The existing
[DatasetWithdrawalRegistry](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/69be5a4083944f4bed5c1cc6077933b006afd23b/codex-rs/hepta-learning-artifacts/src/closure_v2.rs)
stores withdrawn dataset digests and checks the manifest's explicit source list.
It does not resolve a numerical snapshot to raw members or query Memory. The
separate
[prepare_dataset_revocation](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/69be5a4083944f4bed5c1cc6077933b006afd23b/codex-rs/hepta-learning-artifacts/src/dataset_revocation.rs)
prepares revocation of artifacts whose legacy support digest directly matches
the requested dataset. Existing ancestry rules then reject their descendants;
this does not discover an absent raw-source-to-snapshot relation.

A complete repeated-update adapter must therefore retain and revalidate all
inherited source relations, or rely on an authenticated, complete dependency
propagation mechanism in the existing owner. Adding source strings to a pin is
not that mechanism.

A smaller first integration can explicitly support one source revision, one
frozen ledger dataset, one fixed producer and one update from an actually
constructed deterministic readout prior. The host should construct and publish
that prior through the existing artifact owner, check its actual bytes, and
require the initial generation, no predecessors, no rollback predecessor,
DatasetIndependent provenance and an empty source list. It should reject using
the trained successor as another parent until inherited-source checking exists.

Current V2 manifest validation permits DatasetIndependent with an empty source
list and rejects DatasetDerived with an empty list. However, it does not require
DatasetIndependent to have no predecessors. The declaration alone does not
prove that caller-supplied parameters have never been trained. The restricted
host must establish the actual deterministic construction. If the encoder was
externally pretrained, the resulting claim is limited to the readout prior's
Replay history, not to the entire model having no training sources.

For that first integration, a new explicit ridge source-binding version should
leave V1 bytes unchanged, bind the canonical row admission to the exact
numerical snapshot, and require the complete source union. The row admission
must remain reconstructible from real owner-read inputs. Cold loading should
rebuild and compare that relation before loading the published head; it need
not refit the model or call the teacher again. Fitting, publication and current
use still need the real Memory and ledger checks described above.

These are implementation requirements established by source review, not a
production implementation or a completed one-hop test.

## 7. First recommended integration test — NOT IMPLEMENTED OR RUN

### Actual Replay withdrawal after row admission

The highest-value initial negative test is:

**After creating a source-bound numerical snapshot, revoke Replay through the
actual Memory owner; the retained snapshot must not continue fitting or
publication.**

Use the existing test fixtures for Memory, `LedgerWriter` and the durable
publication owner.

1. Append an actual source and Memory revision in `CognitiveStore`, then obtain
   Replay through `grant_shared_experience`.
2. Produce and freeze the actual ledger records and validate the existing
   Decision/source relations.
3. Call the production row producer to obtain `HeadStatisticsV1` and its complete
   source binding.
4. Call `revoke_shared_experience`; close and reopen the source store.
5. Attempt fitting or publication using the retained numerical snapshot.
6. Assert owner-backed admission failure and no new candidate publication,
   artifact registry record or journal mutation.
7. Run the positive control with the still-valid grant through the real ridge
   fitter, actual artifact owner and cold payload loading.
8. Revoke that source after publication, restart, and require load/use to fail.
   Preserve the original publication ACK as a historical fact.

This crosses the missing boundary. It differs materially from the existing
ridge test that manually withdraws the numerical snapshot digest.

Subsequent controls should cover duplicate underlying sources across
repartitioning, changed encoder/action schema, and interrupted publication using
the existing recovery mechanism.

The native driver fixture can then supply the observed-input end of the test.
Its actual App Server/adapter path is useful interoperability evidence, but a
qualification provider fixture is not external-user permission or model-quality
evidence.

## 8. Completion boundary

A bounded integration is feasible with the current ownership components. It
does not require a new owner.

The current code and existing tests do not establish:

- Current Replay permission for every ridge training row.
- A real contextual feature/target producer from captured teacher trajectories.
- Propagation from original source membership to the numerical snapshot.
- Automatic invalidation of a ridge candidate when its original Memory grant
  changes.
- Usefulness of the resulting complete policy or permission to install it.

The theory's dependency closure,
`S_child = S_parent union union_i S(i)`, must become an actual owner-maintained
relation. A string, summary or digest by itself is not that relation.

## Audit execution note

The source reads and cross-reference searches underlying this audit completed
successfully. Two final supplementary read-only searches failed when the cloud
exec-server disconnected and its recovery timed out; the environment then became
offline. No Rust write or test run occurred as a result of those calls. The
findings above do not depend on those failed searches.

This file is audit evidence and a concrete implementation proposal. It does not
change runtime authority, enable production training, activate a model, execute
withdrawal migration or close the proposed source-to-row integration.

### Follow-up source review and build preparation

The follow-up reread the fixed-commit Agentd host, Memory, ridge and artifact
interfaces and independently checked the two withdrawal files cited in section
6.5. It found that the available three-crate numerical build does not contain
the complete Agentd integration. Other inspected Agentd source caches did not
contain this baseline's ridge artifact implementation and were not substituted
for the pinned source.

The first attempt to download the full fixed-commit GitHub archive ended after
a 180-second subprocess timeout. The retained 2,010,345-byte gzip contains actual
repository members, rather than a short redirect response, but a structural
read reports `unexpected end of data` after 635 members. It was not used as build
input. This is a recoverable source-transfer failure, not evidence that the
integration cannot be built. A longer durable transfer and exact dependency
closure inspection were started subsequently; neither is a passed build or a
runtime integration test at this document revision.

No production Rust modification or Rust test run was performed by this
follow-up. The source-row and inherited-source integration remain open.
