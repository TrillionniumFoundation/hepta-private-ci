//! Synthetic numeric data/credentials, original durable owners and actual files.
use std::fs::File;
use std::fs::OpenOptions;
use std::path::{Path, PathBuf};
use codex_hepta_learning_ledger::DatasetSnapshotReceiptV3;
use codex_hepta_neuron::{FileAnchorWitnessStore, JournalAnchor, JournalScope, WitnessStoreError};
use codex_hepta_types::{FixedQ32, Generation};
use ed25519_dalek::{Signer, SigningKey};
use crate::SignedDecisionReplayBindingV1;
use super::*;
use super::head_support::{Bound, CommitTiming, GrantScope, Target};

pub(super) struct Prepared {
    pub bound: Bound,
    pub dataset: DatasetSnapshotReceiptV3,
    pub relations: Vec<SignedDecisionReplayBindingV1>,
    pub attempt: CellTerminalHeadFitAttemptV1,
    pub request: artifacts::LearningArtifactPublishRequestV1,
    pub owner: artifacts::LearningArtifactOwnerService,
    pub root: PathBuf,
}

impl Prepared {
    pub async fn publish(&mut self) -> Result<PublishedCellTerminalHeadV1, Error> {
        self.bound.host.publish_cell_terminal_head_v1(&self.attempt, &mut self.bound.cell, &definition(),
            &self.bound.fixture.learning, &mut self.owner, &self.request).await
    }
    pub async fn load(&mut self, spec: CellTerminalHeadLoadSpecV1) -> Result<LoadedCellTerminalHeadV1, Error> {
        let row = self.bound.freeze(&self.dataset, &self.relations).await?;
        let (snapshot, payload) = files(&self.root, &self.owner, &spec);
        self.bound.host.load_cell_terminal_head_v1(row, spec, snapshot, payload, &mut self.bound.cell,
            &definition(), &self.bound.fixture.learning, &self.owner).await
    }
}

pub(super) async fn prepare() -> Prepared {
    let mut bound = Bound::new(CommitTiming::Timely, vec![id("read"), id("abstain")], GrantScope::ExactProfile).await;
    bound.append_outcome(bound.outcome("first", Target::Terminal(FixedQ32::ONE), None)).expect("original Observer append");
    let (dataset, relations) = bound.dataset("publication-dataset");
    let row = bound.freeze(&dataset, &relations).await.expect("current original sources");
    let attempt = bound.host.fit_cell_terminal_head_v1(&row, &mut bound.cell, &definition(), &bound.fixture.learning,
        &bound.base, codex_hepta_neuron::MaskedHeadRidgeConfigV1 { lambda_q24: 1 << 24, maximum_parameter_error_q24: 16 })
        .await.expect("single fixture numeric attempt");
    let descriptor = CellTerminalPublicationDescriptorV1::from_attempt(&attempt).expect("valid E fit");
    let root = bound.fixture.root.path().join("trained-head-artifacts");
    let owner = runtime::artifact_owner(&root, bound.fixture.signing.now);
    let request = publication_request(&descriptor, &owner);
    Prepared { bound, dataset, relations, attempt, request, owner, root }
}

// The independent fixture authority signs the exact declared registration.
// Production F receives this existing signed request and owns no signing key.
fn publication_request(descriptor: &CellTerminalPublicationDescriptorV1, owner: &artifacts::LearningArtifactOwnerService)
    -> artifacts::LearningArtifactPublishRequestV1
{
    let now = now_ms().expect("host clock");
    let b = &descriptor.binding;
    let admission = artifacts::admit_manifest_at_withdrawal_head_v3(owner.withdrawal_registry(),
        owner.withdrawal_registry().head_digest(), artifacts::LearningArtifactManifestV2 {
            artifact_id: id("fixture-trained-terminal-head"), kind: artifacts::ArtifactKind::Parameters,
            generation: b.head_pin.generation, provenance_mode: artifacts::ProvenanceModeV1::DatasetDerived,
            source_dataset_digests: vec![b.dataset_digest], lineage_digests: b.lineage_digests(),
            predecessor_ids: vec![], rollback_predecessor: None, bytes_digest: b.head_pin.payload_digest,
            encoded_size_bytes: b.payload_bytes, training_code_digest: d("fixture-head-training-code"),
            runtime_tuple_digest: d("fixture-q24-head-runtime"), device_profile_digest: d("fixture-head-device"),
            objective_class_digest: b.objective_digest, compatibility_digest: b.profile_digest,
            schema_profile_digest: CellTerminalHeadPublicationBindingV1::schema_profile_digest(),
            normalization_digest: b.normalization_digest, producer_id: id("native-cell-producer"),
            created_at: now, expires_at: now + 30_000,
        }, now).expect("original withdrawal-bound manifest");
    let operation_id = id("publish-terminal-head");
    let predecessor = owner.registry().snapshot().head_digest;
    let preview = artifacts::ArtifactPublicationTransactionV1::begin(operation_id.clone(), admission.clone(),
        owner.withdrawal_registry(), owner.registry(), predecessor, now).expect("independent pure preview");
    let value = &admission.validated_manifest.manifest;
    let mut staged = owner.registry().clone();
    staged.append(artifacts::ArtifactEvent::Register {
        event_id: id(&format!("artifact-publication:{}", preview.intent().intent_digest)),
        manifest: artifacts::ArtifactManifest { artifact_id: value.artifact_id.clone(), kind: value.kind,
            generation: value.generation, predecessor_id: None, content_digest: value.bytes_digest,
            objective_digest: value.objective_class_digest, support_digest: admission.validated_manifest.manifest_digest,
            producer_id: value.producer_id.clone(), compatibility_digest: value.compatibility_digest, encoded_size_bytes: value.encoded_size_bytes },
    }).expect("authority's expected compatibility registration");
    let key = SigningKey::from_bytes(&[9; 32]);
    let mut signed_current_head = artifacts::SignedCurrentArtifactHeadV1 {
        withdrawal_scope_digest: owner.withdrawal_registry().scope_digest().expect("scope"), binding: d("native-artifact-binding"),
        witness: artifacts::RegistryHeadWitnessV1 { registry_id: id("native-artifacts"), generation: Generation::new(1).expect("fixture genesis"),
            head_digest: staged.snapshot().head_digest, predecessor_head_digest: predecessor, authority_epoch: 1,
            signer_id: id("native-artifact-authority"), signing_key_digest: Digest32::of_bytes(&key.verifying_key().to_bytes()),
            issued_at: now, expires_at: now + 30_000 }, signature: [0; 64],
    };
    signed_current_head.signature = key.sign(&signed_current_head.signing_bytes()).to_bytes();
    // Deliberately stale caller observation: F must obtain its actual host time.
    artifacts::LearningArtifactPublishRequestV1 { operation_id, admission, payload: descriptor.payload.clone(),
        signed_current_head, expected_registry_predecessor_head: predecessor, now: 0 }
}

pub(super) fn paths(root: &Path, owner: &artifacts::LearningArtifactOwnerService, spec: &CellTerminalHeadLoadSpecV1) -> (PathBuf, PathBuf) {
    let current = owner.current_registry_view(now_ms().expect("clock")).expect("real current registry");
    let receipt = current.receipt();
    (root.join("registries").join(format!("{}-{}.snapshot", receipt.head_digest, receipt.file_digest)),
        root.join("payloads").join(format!("{}-{}.bin", spec.manifest.manifest.artifact_id, spec.binding.head_pin.payload_digest)))
}

pub(super) fn files(root: &Path, owner: &artifacts::LearningArtifactOwnerService, spec: &CellTerminalHeadLoadSpecV1) -> (File, File) {
    let (snapshot, payload) = paths(root, owner, spec);
    (File::open(snapshot).expect("actual owner snapshot"), File::open(payload).expect("actual owner payload"))
}

/// Fault only after the real artifact owner has durably ACKed. Before that,
/// every witness operation is delegated to the original recovered file store.
pub(super) struct FailAfterAck {
    inner: FileAnchorWitnessStore,
    ack_path: PathBuf,
}
impl AnchorWitnessStore for FailAfterAck {
    fn current(&self) -> Result<Option<JournalAnchor>, WitnessStoreError> {
        if self.ack_path.exists() { return Err(WitnessStoreError::Io(std::io::ErrorKind::PermissionDenied)); }
        self.inner.current()
    }
    fn compare_and_swap(&mut self, expected: Option<JournalAnchor>, next: JournalAnchor) -> Result<(), WitnessStoreError> {
        self.inner.compare_and_swap(expected, next)
    }
}

pub(super) fn post_ack_failing_cell(root: &Path, artifacts_root: &Path, operation: &codex_hepta_types::StableId)
    -> CellOwnerJournalV1<FailAfterAck>
{
    let file = |name| OpenOptions::new().read(true).write(true).open(root.join(name)).expect("existing Cell file");
    let inner = FileAnchorWitnessStore::open(file("cell-witness"), JournalScope {
        scope_digest: d("separate-cell-witness"), objective_digest: d("native-objective"),
    }, Generation::new(1).expect("original generation"), 64).expect("original witness recovery");
    let ack_path = artifacts_root.join("transactions").join(format!("{}-4.checkpoint", Digest32::of_bytes(operation.as_str().as_bytes())));
    CellOwnerJournalV1::open(file("cell-journal"), FailAfterAck { inner, ack_path }, vec![codex_hepta_neuron::CellJournalPartitionV1 {
        definition: definition(), scope: source_support::input().scope, source_frontier: d("frontier"), writer_epoch: 1,
    }], 64).expect("real Cell replay before fault")
}
