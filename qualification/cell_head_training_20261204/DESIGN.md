# Original durable Cell head-training attempt

Base: published PR 8000, commit `3a001eaa79bdfc149d42afbd3120a327c80a1939`,
tree `f0d4b5c78263793decb0d66acf9c562afc70679b`. This work is isolated in
`cell-training-owner`; the previously qualified 91 source files remain frozen in
`cell-recovery-integration` and PR 8000.

## Narrow executable slice

The existing `CellHeadUpdateLearnerV1` already validates actual shared Encoder
batches, exact action interpretation, parent artifact, an adjacent-generation
retention set, solver budgets and unchanged frozen channels. Its original
attempt receipt and ordinary candidate artifact were only process-local. A
restart could not distinguish an unstarted admission from a completed result
whose acknowledgement was lost.

`CellHeadTrainingJournalV1<W: AnchorWitnessStore>` owns one explicit proposal in
the host's unique original file and independently scoped witness. Its states are
`Empty`, `AdmittedUnknown`, and `Completed`. A fresh admission durably retains the
complete canonical request, actual parent artifact, action binding, source scope,
route/action/target interpretation, canonical observed training and retention
rows, and two original-owner authorization observations. Only then does it return
a non-cloneable permit borrowing the journal, actual learner, and original
authorization adapter exclusively. Consuming that permit rechecks both owners,
enters the actual numerical learner once, and persists the exact result and
ordinary candidate bytes. NoUpdate and errors are original terminal results too.

Cold open verifies the original frame chain and independent witness. It may
retain and acknowledge a complete lost-ack frame. It refuses acknowledged
history rollback before trimming an incomplete suffix. It never reconstructs a
learner, issues the original permit, or implicitly reruns a fit. An admitted
record without a witnessed complete outcome means unknown, not success and not
proof of zero execution. A process-local fit result remains available from its
actual learner if completion persistence fails.

This is not a claim that deterministic numerical work can never be recomputed.
A separately identified attempt can be explicitly admitted under current
permissions and a new bounded budget. Its host must retain the original
source/parent/row use history; repeating work does not create another useful-work
credit. All candidate and attempt authority remains `DENY_ALL`.

## Complete observations without counterfeit Encoder capabilities

The learner retains its existing canonical dataset preimage instead of discarding
it after hashing. Request encoding is extracted unchanged into one shared
function. The action constructor retains the actual binding and supervision
specification. The numerical algorithm, request digest, dataset digest, objectives
and generations do not change.

The new owner accepts the ordinary per-row action-only profile. Statistics-backed
proposals and action-and-value proposals are refused by this initial profile;
the former require complete durable moments admission, and missing value labels
must not be synthesized from an observed action. Stored row values are data.
Neither canonical decoding nor recovery can construct `SharedFeatureBatchV1`.

Cold completion uses the original `CellHeadArtifactV1::from_bytes` codec, checks
canonical byte equality, exact request/parent/candidate identities and changed
parameter mask, and verifies unchanged value, uncertainty and abstention
parameters. The in-memory numerical attempt's counters and elapsed window are
retained exactly. That elapsed window excludes earlier construction and journal
storage; it is not presented as end-to-end training latency or physical CPU cost.

## Two permissions and their current production boundary

The host supplies `CellHeadTrainingAuthorizationOwnerV1`, with separate live
`read_source_use` and `read_model_update` methods. It receives the complete actual
inputs, not merely an unchecked use digest. Public requests cannot inject an
implementation, boolean permission, or retained unsigned receipt. Matching
owner names and digests are checked for binding; they do not authenticate a
caller-selected owner.

The existing production source API is
`CognitiveStore::read_shared_experience(consumer, policy_id,
SharedExperiencePurposeV1::Replay { parameter_scope, artifact_consumer })`, then
`revalidate_shared_experience(&SharedExperienceUseV1)`. Its result is an actual
owner-produced private use value, not a deserializable capability. This source
permission does not by itself authorize a model update. The Agentd capture's
fixed `native.terminal` scope cannot be widened into a head-training grant.
There is deliberately no production authorization adapter in this Neuron slice.
The future adapter must reside where the real Store and original model-update
owner are available; externally supplied descriptors are insufficient.

This first profile is conservative: the current source frontier must equal the
request's frozen source frontier, and every authorization observation must remain
exactly equal from admission to run. A harmless append or lawful revision that
changes the observation can therefore refuse a pending permit. Frozen source
cuts and evolving current policy are distinct. Accepting continued use after an
advance requires an explicit authenticated proof, not relaxed equality checks.
Sequential readbacks from two owners are not an atomic cross-owner revocation
transaction. A grant may change after the read. The completed fit remains a
historical fact; later artifact selection/use needs current withdrawal and
adoption checks.

## Ownership and crash semantics

The existing `LockedFile` and `FileAnchorWitnessStore` provide the file and
witness ownership mechanisms. They exclude cooperating processes on the same
original file. Rust exclusive borrows constrain one live handle. The host must
route an attempt ID to its unique original objects, preserve directory
durability and authenticate the independently scoped witness. Copying files,
rewinding both stores, sharing cloned open descriptions or choosing a different
owner does not establish a distributed exactly-once protocol. Cross-host leases,
Byzantine agreement and reward accounting are outside this owner.

Each journal has exactly two bounded frames: admission and completion. Each is
at most 8 MiB, with a total journal bound of 40 + 2 × (8 MiB + 36) bytes. Existing
raw dataset, head dimensions, row count, canonical artifact and numerical budget
limits remain in force. No long-running background loop or GPU job is introduced.

## Qualification design

The fixture uses the existing formal Cell APIs for six sequential committed
source operations: prepare, infer, decide and commit. Their model responses are
controlled fixture data, not an external provider experiment. The original
`CellOwnerJournalV1::witnessed_history` re-reads those exact states and actions.
The actual `CellActivationIdentityEncoderV1` produces training and adjacent-
generation retention batches. Observed action IDs become explicit one-hot
targets; no value targets are invented. This tests ownership composition and
durability, not generalization or transfer.

A separate persistent fixture administration owner supplies independently
checked source-use and model-update policies. Its trusted dependency injection
is declared as a fixture, not production authorization. Policy mutation tests
change that original owner's stored state. The training journal still receives
only the live owner interface.

The planned native checks cover exact ordinary candidate cold load, original
NoUpdate and a real retention refusal, independent source/update denial, current
revocation and harmless revision changes, misbound owner results, budget
preflight, original file lock exclusion, acknowledgement loss at both frames,
acknowledged rollback, and incomplete suffix repair. A subprocess exits without
unwinding after admission and after completion. Its parent opens the same files
and witness, verifies unknown versus exact original result, and refuses to mint
the original permit. No test treats a successful write as proof of useful work.

## Review stages and native input provenance

The smallest complete slice spans three reviewable layers: unchanged request
encoding plus retained actual inputs; canonical records plus the two-frame
storage owner; public live permit plus crash composition qualification. The
first two layers alone do not close durable training ownership. Production
modules are kept separate and below the repository's 500-line target. Final
diff size and native results will be recorded after qualification.

The native source is independently copied from the previously qualified full
Cell/main tree, then the eight exact published PR 8000 metadata/evidence blobs
are installed and the entire Git tree recomputed. An initial copy included one
Git-ignored prior nextest `junit.xml`. The complete base-tree gate rejected that
input before compilation. The discarded new copy of that report and the failed
preparation are retained as evidence; only this new source copy is repaired.
No frozen source, evidence or other agent's target is changed. Compilation uses
one CPU, 4 GiB RAM, an independently copied idle target and the original scoped
`just test` recipe. The final fix/format stage is followed by no test rerun.
