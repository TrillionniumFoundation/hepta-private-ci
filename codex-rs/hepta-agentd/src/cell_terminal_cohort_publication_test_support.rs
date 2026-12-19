//! Synthetic numeric data/credentials, original durable owners and actual files.
use super::cohort_support::Case;
use super::cohort_support::SecondRow;
use super::head_support::CommitTiming;
use super::head_support::GrantScope;
use super::*;
use crate::CellTerminalHeadPublicationErrorV1 as PublicationError;
use crate::SignedDecisionReplayBindingV1;
use codex_hepta_learning_ledger::DatasetSnapshotReceiptV3;
use codex_hepta_neuron::FileAnchorWitnessStore;
use codex_hepta_neuron::JournalAnchor;
use codex_hepta_neuron::JournalScope;
use codex_hepta_neuron::WitnessStoreError;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::Generation;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use std::fs::File;
use std::fs::OpenOptions;
use std::path::Path;
use std::path::PathBuf;

pub(super) struct Prepared {
    pub case: Case,
    pub dataset: DatasetSnapshotReceiptV3,
    pub relations: Vec<SignedDecisionReplayBindingV1>,
    pub attempt: CellTerminalCohortFitAttemptV1,
    pub request: artifacts::LearningArtifactPublishRequestV1,
    pub owner: artifacts::LearningArtifactOwnerService,
    pub root: PathBuf,
}

impl Prepared {
    pub async fn publish(&mut self) -> Result<PublishedCellTerminalCohortHeadV1, PublicationError> {
        self.case
            .bound
            .host
            .publish_cell_terminal_cohort_head_v1(
                &self.attempt,
                &mut self.case.bound.cell,
                &definition(),
                &self.case.bound.fixture.learning,
                &mut self.owner,
                &self.request,
            )
            .await
    }
    pub async fn load(
        &mut self,
        spec: CellTerminalCohortHeadLoadSpecV1,
    ) -> Result<LoadedCellTerminalCohortHeadV1, PublicationError> {
        let row = self.case.freeze(&self.dataset, &self.relations).await?;
        let (snapshot, payload) = files(&self.root, &self.owner, &spec);
        self.case
            .bound
            .host
            .load_cell_terminal_cohort_head_v1(
                row,
                spec,
                snapshot,
                payload,
                &mut self.case.bound.cell,
                &definition(),
                &self.case.bound.fixture.learning,
                &self.owner,
            )
            .await
    }
}

pub(super) async fn prepare() -> Prepared {
    let mut case = Case::new(
        CommitTiming::Timely,
        vec![id("read"), id("abstain")],
        SecondRow::Terminal(FixedQ32::from_raw(2 << 32)),
        GrantScope::ExactProfile,
    )
    .await;
    let (dataset, relations) = case.dataset("cohort-publication-dataset");
    let frozen = case
        .freeze(&dataset, &relations)
        .await
        .expect("complete original sources");
    let attempt = case
        .bound
        .host
        .fit_cell_terminal_cohort_v1(
            &frozen,
            &mut case.bound.cell,
            &definition(),
            &case.bound.fixture.learning,
            &case.bound.base,
            codex_hepta_neuron::MaskedHeadRidgeConfigV1 {
                lambda_q24: 1 << 24,
                maximum_parameter_error_q24: 16,
            },
        )
        .await
        .expect("one N2 fixture numeric attempt");
    let descriptor =
        CellTerminalCohortPublicationDescriptorV1::from_attempt(&attempt).expect("valid K fit");
    let root = case.bound.fixture.root.path().join("cohort-head-artifacts");
    let owner = runtime::artifact_owner(&root, case.bound.fixture.signing.now);
    let request = publication_request(&descriptor, &owner);
    Prepared {
        case,
        dataset,
        relations,
        attempt,
        request,
        owner,
        root,
    }
}

// The independent fixture authority signs the exact declared registration.
// Production L receives this existing signed request and owns no signing key.
pub(super) fn publication_request(
    descriptor: &CellTerminalCohortPublicationDescriptorV1,
    owner: &artifacts::LearningArtifactOwnerService,
) -> artifacts::LearningArtifactPublishRequestV1 {
    let now = now_ms().expect("host clock");
    let b = &descriptor.binding;
    let admission = artifacts::admit_manifest_at_withdrawal_head_v3(
        owner.withdrawal_registry(),
        owner.withdrawal_registry().head_digest(),
        artifacts::LearningArtifactManifestV2 {
            artifact_id: id("fixture-trained-terminal-cohort-head"),
            kind: artifacts::ArtifactKind::Parameters,
            generation: b.head_pin.generation,
            provenance_mode: artifacts::ProvenanceModeV1::DatasetDerived,
            source_dataset_digests: vec![b.dataset_digest],
            lineage_digests: b.lineage_digests(),
            predecessor_ids: vec![],
            rollback_predecessor: None,
            bytes_digest: b.head_pin.payload_digest,
            encoded_size_bytes: b.payload_bytes,
            training_code_digest: d("fixture-head-training-code"),
            runtime_tuple_digest: d("fixture-q24-head-runtime"),
            device_profile_digest: d("fixture-head-device"),
            objective_class_digest: b.objective_digest,
            compatibility_digest: b.profile_digest,
            schema_profile_digest: CellTerminalCohortPublicationBindingV1::schema_profile_digest(),
            normalization_digest: b.normalization_digest,
            producer_id: id("native-cell-producer"),
            created_at: now,
            expires_at: now + 30_000,
        },
        now,
    )
    .expect("original withdrawal-bound manifest");
    let operation_id = id("publish-terminal-cohort-head");
    let predecessor = owner.registry().snapshot().head_digest;
    let preview = artifacts::ArtifactPublicationTransactionV1::begin(
        operation_id.clone(),
        admission.clone(),
        owner.withdrawal_registry(),
        owner.registry(),
        predecessor,
        now,
    )
    .expect("independent pure preview");
    let value = &admission.validated_manifest.manifest;
    let mut staged = owner.registry().clone();
    staged
        .append(artifacts::ArtifactEvent::Register {
            event_id: id(&format!(
                "artifact-publication:{}",
                preview.intent().intent_digest
            )),
            manifest: artifacts::ArtifactManifest {
                artifact_id: value.artifact_id.clone(),
                kind: value.kind,
                generation: value.generation,
                predecessor_id: None,
                content_digest: value.bytes_digest,
                objective_digest: value.objective_class_digest,
                support_digest: admission.validated_manifest.manifest_digest,
                producer_id: value.producer_id.clone(),
                compatibility_digest: value.compatibility_digest,
                encoded_size_bytes: value.encoded_size_bytes,
            },
        })
        .expect("authority's expected compatibility registration");
    let key = SigningKey::from_bytes(&[9; 32]);
    let mut signed_current_head = artifacts::SignedCurrentArtifactHeadV1 {
        withdrawal_scope_digest: owner.withdrawal_registry().scope_digest().expect("scope"),
        binding: d("native-artifact-binding"),
        witness: artifacts::RegistryHeadWitnessV1 {
            registry_id: id("native-artifacts"),
            generation: Generation::new(1).expect("fixture genesis"),
            head_digest: staged.snapshot().head_digest,
            predecessor_head_digest: predecessor,
            authority_epoch: 1,
            signer_id: id("native-artifact-authority"),
            signing_key_digest: Digest32::of_bytes(&key.verifying_key().to_bytes()),
            issued_at: now,
            expires_at: now + 30_000,
        },
        signature: [0; 64],
    };
    signed_current_head.signature = key.sign(&signed_current_head.signing_bytes()).to_bytes();
    // Deliberately stale caller observation: L must obtain its actual host time.
    artifacts::LearningArtifactPublishRequestV1 {
        operation_id,
        admission,
        payload: descriptor.payload.clone(),
        signed_current_head,
        expected_registry_predecessor_head: predecessor,
        now: 0,
    }
}

pub(super) fn paths(
    root: &Path,
    owner: &artifacts::LearningArtifactOwnerService,
    spec: &CellTerminalCohortHeadLoadSpecV1,
) -> (PathBuf, PathBuf) {
    let current = owner
        .current_registry_view(now_ms().expect("clock"))
        .expect("real current registry");
    let receipt = current.receipt();
    (
        root.join("registries").join(format!(
            "{}-{}.snapshot",
            receipt.head_digest, receipt.file_digest
        )),
        root.join("payloads").join(format!(
            "{}-{}.bin",
            spec.manifest.manifest.artifact_id, spec.binding.head_pin.payload_digest
        )),
    )
}

pub(super) fn files(
    root: &Path,
    owner: &artifacts::LearningArtifactOwnerService,
    spec: &CellTerminalCohortHeadLoadSpecV1,
) -> (File, File) {
    let (snapshot, payload) = paths(root, owner, spec);
    (
        File::open(snapshot).expect("actual owner snapshot"),
        File::open(payload).expect("actual owner payload"),
    )
}

/// Fault only after the real artifact owner has durably ACKed. Before that,
/// every witness operation is delegated to the original recovered file store.
pub(super) struct FailAfterAck {
    inner: FileAnchorWitnessStore,
    ack_path: PathBuf,
}
impl AnchorWitnessStore for FailAfterAck {
    fn current(&self) -> Result<Option<JournalAnchor>, WitnessStoreError> {
        if self.ack_path.exists() {
            return Err(WitnessStoreError::Io(std::io::ErrorKind::PermissionDenied));
        }
        self.inner.current()
    }
    fn compare_and_swap(
        &mut self,
        expected: Option<JournalAnchor>,
        next: JournalAnchor,
    ) -> Result<(), WitnessStoreError> {
        self.inner.compare_and_swap(expected, next)
    }
}

pub(super) fn post_ack_failing_cell(
    root: &Path,
    artifacts_root: &Path,
    operation: &codex_hepta_types::StableId,
) -> CellOwnerJournalV1<FailAfterAck> {
    let file = |name| {
        OpenOptions::new()
            .read(true)
            .write(true)
            .open(root.join(name))
            .expect("existing Cell file")
    };
    let inner = FileAnchorWitnessStore::open(
        file("cell-witness"),
        JournalScope {
            scope_digest: d("separate-cell-witness"),
            objective_digest: d("native-objective"),
        },
        Generation::new(1).expect("original generation"),
        64,
    )
    .expect("original witness recovery");
    let ack_path = artifacts_root.join("transactions").join(format!(
        "{}-4.checkpoint",
        Digest32::of_bytes(operation.as_str().as_bytes())
    ));
    CellOwnerJournalV1::open(
        file("cell-journal"),
        FailAfterAck { inner, ack_path },
        vec![codex_hepta_neuron::CellJournalPartitionV1 {
            definition: definition(),
            scope: source_support::input().scope,
            source_frontier: d("frontier"),
            writer_epoch: 1,
        }],
        64,
    )
    .expect("real Cell replay before fault")
}
