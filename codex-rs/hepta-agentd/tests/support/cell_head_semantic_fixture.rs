//! Real artifact publisher/CURRENT/selection/bundle owner and numeric test head.
//! Toy rows, Echo encoder and fixture signatures are not product permissions.
use codex_hepta_agentd::*;
use codex_hepta_learning_artifacts::*;
use codex_hepta_neuron::*;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;

use super::cell_support;
use super::cell_support::digest;
use super::cell_support::id;
use super::selection_support::SelectionFixture;
use super::support::FixtureValue;
use super::support::PublicationAttempt;
use super::support::PublicationFixture;

pub const Q: i64 = 1 << 24;

pub struct SemanticFixture {
    pub publication: PublicationFixture,
    pub artifacts: LearningArtifactOwnerService,
    pub bundles: CellParameterBundleOwnerV1,
    pub head: LoadedPublishedCellHeadV1,
    pub candidate: CellHeadRidgeCandidateV1,
    pub original_statistics: HeadStatisticsV1,
    pub selection: SelectionFixture,
}

impl SemanticFixture {
    pub fn new(canonical_profile: bool) -> Self {
        let publication = PublicationFixture::new(id("fixture:producer"));
        let mut artifacts = LearningArtifactOwnerService::open(publication.config.clone()).fixture();
        let base = publish_component(&publication, &mut artifacts, "base", ArtifactKind::Model);
        let adapter = publish_component(&publication, &mut artifacts, "adapter", ArtifactKind::Parameters);
        let (source, mut declaration, mut statistics) = cell_support::learning_inputs();
        if canonical_profile {
            declaration.contract = cell_head_direct_q24_contract_v1(
                &source, declaration.contract.action_ids.clone(), Q).fixture();
            statistics = HeadStatisticsV1::from_rows(declaration.contract.clone(), &[
                HeadTrainingRowV1 { sample_id: digest("fixture:left"), features_q24: vec![-Q], targets_q24: vec![Q, 0] },
                HeadTrainingRowV1 { sample_id: digest("fixture:right"), features_q24: vec![Q], targets_q24: vec![0, Q] },
            ]).fixture();
        }
        let candidate = propose_cell_head_ridge_v1(&source, &declaration, &statistics, Q, 8 * Q as u64).fixture();
        let manifest = publish_head(&publication, &mut artifacts, &candidate, "artifact:head-8");
        let mut bundles = CellParameterBundleOwnerV1::new(digest("fixture:bundle-scope")).fixture();
        let adapter = component("component:adapter", adapter);
        let head_component = component("component:head", reference(&manifest));
        let mut bundle = CellParameterBundleV1 {
            bundle_id: id("bundle:semantic:1"),
            identity: CellIdentityV1 {
                cell_id: candidate.head().cell_id().clone(), child_id: id("child:semantic:1"),
                generation: Generation::new(1).fixture(), scope_digest: bundles.scope_digest(),
                lineage_digest: Digest32::ZERO,
            },
            parent_predecessor: None,
            shared_base: base.clone(), adapter: adapter.clone(), head: head_component.clone(),
            state_schema_digest: digest("fixture:state-schema"),
            optimizer_lineage_digest: digest("fixture:optimizer"),
            artifact_manifest: CellArtifactManifestV1::from_entries(id("manifest:bundle"), vec![
                base, adapter.artifact, head_component.artifact,
            ]).fixture(),
            rollback_target: None, bundle_digest: Digest32::ZERO,
        };
        bundle.seal().fixture();
        bundles.append(Digest32::ZERO, bundle).fixture();
        let files = publication.files_for_payload(&artifacts, &manifest.manifest.artifact_id, manifest.manifest.bytes_digest);
        let head = LoadedPublishedCellHeadV1::load(&artifacts, files.0, files.1, manifest,
            &cell_support::source(), /*now*/ 50).fixture();
        let selection = SelectionFixture::new(&publication.config.trust);
        Self { publication, artifacts, bundles, head, candidate,
            original_statistics: statistics, selection }
    }

    pub fn declare(&mut self) -> Result<PreparedCellHeadSemanticRecordV1, CellHeadSemanticErrorV1> {
        PreparedCellHeadSemanticRecordV1::declare(&self.artifacts, &self.bundles, &mut self.head,
            id("fixture:producer"), self.candidate.declaration().contract.action_ids.clone(), Q, /*now*/ 50)
    }

    pub fn record_request(
        &self,
        record: &PreparedCellHeadSemanticRecordV1,
        artifact: &str,
        payload: Vec<u8>,
    ) -> LearningArtifactPublishRequestV1 {
        self.publication.request_payload_at(&self.artifacts, LearningArtifactManifestV2 {
            artifact_id: id(artifact), kind: ArtifactKind::Parameters,
            generation: record.contract().generation,
            provenance_mode: ProvenanceModeV1::DatasetDerived,
            source_dataset_digests: record.source_dataset_digests().to_vec(),
            lineage_digests: record.required_lineage_digests().to_vec(),
            predecessor_ids: Vec::new(), rollback_predecessor: None,
            bytes_digest: Digest32::of_bytes(&payload), encoded_size_bytes: payload.len() as u64,
            training_code_digest: digest("fixture:semantic-code"),
            runtime_tuple_digest: digest("fixture:semantic-runtime"),
            device_profile_digest: digest("fixture:semantic-host"),
            objective_class_digest: record.contract().objective_digest,
            compatibility_digest: record.contract().digest().fixture(),
            schema_profile_digest: cell_head_semantic_record_schema_v1(),
            normalization_digest: record.contract().normalization_digest,
            producer_id: record.publisher_id().clone(), created_at: 50, expires_at: 500,
        }, payload, attempt(&self.artifacts, &format!("publish:{artifact}")))
    }

    pub fn publish_record(&mut self, record: &PreparedCellHeadSemanticRecordV1, artifact: &str) -> LearningArtifactPublishRequestV1 {
        let request = self.record_request(record, artifact, record.payload().to_vec());
        let receipt = record.publish(&mut self.artifacts, &self.bundles, &mut self.head,
            request.clone(), /*now*/ 50).fixture();
        pretty_assertions::assert_eq!(receipt.authority, AuthorityPosture::DENY_ALL);
        assert!(self.artifacts.acknowledged_publication_receipt(&request).fixture().is_some());
        request
    }

    pub fn load_record(&mut self, artifact: &str) -> Result<LoadedCellHeadSemanticRecordV1, CellHeadSemanticErrorV1> {
        let artifact = id(artifact);
        let manifest = self.artifacts.current_artifact_view_v2(&artifact, /*now*/ 50).fixture();
        let files = self.publication.files_for_payload(&self.artifacts, &artifact, manifest.manifest().manifest.bytes_digest);
        let signed = self.selection.sign(&self.artifacts, &artifact, /*now*/ 50, /*expires_at*/ 400);
        LoadedCellHeadSemanticRecordV1::load(&self.artifacts, &self.bundles, &mut self.head,
            (&self.selection.verifier, &signed), files, /*now*/ 50)
    }

    pub fn resolve(&mut self, loaded: &mut LoadedCellHeadSemanticRecordV1, artifact: &str, batch: &SharedFeatureBatchV1) -> Result<CellHeadLearningDeclarationV1, CellHeadSemanticErrorV1> {
        let signed = self.selection.sign(&self.artifacts, &id(artifact), /*now*/ 50, /*expires_at*/ 400);
        loaded.declaration_for_features(&self.artifacts, &self.bundles, &mut self.head,
            (&self.selection.verifier, &signed), batch, /*now*/ 50)
    }

    pub fn successor_bundle(&self, head: CasArtifactRefV1) -> CellParameterBundleV1 {
        let parent = self.bundles.current().fixture();
        let mut bundle = parent.clone();
        let generation = parent.identity.generation.next().fixture();
        bundle.bundle_id = id(&format!("bundle:semantic:{}", generation.get()));
        bundle.identity.child_id = id(&format!("child:semantic:{}", generation.get()));
        bundle.identity.generation = generation;
        bundle.parent_predecessor = Some(CellBundlePredecessorV1 {
            bundle_id: parent.bundle_id.clone(), bundle_digest: parent.bundle_digest,
            generation: parent.identity.generation, lineage_digest: parent.identity.lineage_digest,
        });
        bundle.adapter.mode = CellComponentModeV1::Cloned;
        bundle.adapter.source_artifact_digest = Some(parent.adapter.artifact.content_digest);
        if head == parent.head.artifact {
            bundle.head.mode = CellComponentModeV1::Cloned;
            bundle.head.source_artifact_digest = Some(head.content_digest);
        } else {
            bundle.head.mode = CellComponentModeV1::Reinitialized;
            bundle.head.source_artifact_digest = None;
        }
        bundle.head.artifact = head;
        reseal(&mut bundle);
        bundle
    }

    pub fn install_next_head(&mut self, candidate: CellHeadRidgeCandidateV1) {
        let manifest = publish_head(&self.publication, &mut self.artifacts, &candidate, "artifact:head-9");
        let bundle = self.successor_bundle(reference(&manifest));
        self.bundles.append(self.bundles.head_digest(), bundle).fixture();
        let files = self.publication.files_for_payload(&self.artifacts, &manifest.manifest.artifact_id, manifest.manifest.bytes_digest);
        self.head = LoadedPublishedCellHeadV1::load(&self.artifacts, files.0, files.1, manifest,
            &cell_support::source(), /*now*/ 50).fixture();
        self.candidate = candidate;
    }
}

pub fn reseal(bundle: &mut CellParameterBundleV1) {
    bundle.artifact_manifest = CellArtifactManifestV1::from_entries(
        bundle.artifact_manifest.manifest_id.clone(), vec![bundle.shared_base.clone(),
            bundle.adapter.artifact.clone(), bundle.head.artifact.clone()]).fixture();
    bundle.seal().fixture();
}

fn attempt(owner: &LearningArtifactOwnerService, operation: &str) -> PublicationAttempt {
    PublicationAttempt {
        operation_id: id(operation),
        registry_generation: Generation::new(owner.registry().records().len() as u64 + 1).fixture(),
        now: 50,
    }
}

fn reference(manifest: &ValidatedArtifactManifestV2) -> CasArtifactRefV1 {
    CasArtifactRefV1 {
        artifact_id: manifest.manifest.artifact_id.clone(),
        content_digest: manifest.manifest.bytes_digest,
        manifest_digest: manifest.manifest_digest,
        compatibility_digest: manifest.manifest.compatibility_digest,
        encoded_size_bytes: manifest.manifest.encoded_size_bytes,
    }
}

fn component(component_id: &str, artifact: CasArtifactRefV1) -> CellComponentRefV1 {
    CellComponentRefV1 { component_id: id(component_id), mode: CellComponentModeV1::Reinitialized,
        artifact, source_artifact_digest: None, compatibility_digest: digest("fixture:component-compatibility") }
}

fn publish_component(publication: &PublicationFixture, owner: &mut LearningArtifactOwnerService, label: &str, kind: ArtifactKind) -> CasArtifactRefV1 {
    let payload = format!("fixture immutable {label}").into_bytes();
    let request = publication.request_payload_at(owner, LearningArtifactManifestV2 {
        artifact_id: id(&format!("artifact:{label}")), kind, generation: Generation::new(1).fixture(),
        provenance_mode: ProvenanceModeV1::DatasetIndependent, source_dataset_digests: Vec::new(),
        lineage_digests: vec![digest(&format!("fixture:{label}-lineage"))],
        predecessor_ids: Vec::new(), rollback_predecessor: None,
        bytes_digest: Digest32::of_bytes(&payload), encoded_size_bytes: payload.len() as u64,
        training_code_digest: digest("fixture:component-code"),
        runtime_tuple_digest: digest("fixture:component-runtime"),
        device_profile_digest: digest("fixture:component-host"),
        objective_class_digest: digest("fixture:component-objective"),
        compatibility_digest: digest(&format!("fixture:{label}-compatibility")),
        schema_profile_digest: digest("fixture:component-schema"),
        normalization_digest: digest("fixture:component-units"),
        producer_id: id("fixture:producer"), created_at: 50, expires_at: 500,
    }, payload, attempt(owner, &format!("publish:{label}")));
    let manifest = request.admission.validated_manifest.clone();
    owner.publish(request).fixture();
    reference(&manifest)
}

fn publish_head(publication: &PublicationFixture, owner: &mut LearningArtifactOwnerService, candidate: &CellHeadRidgeCandidateV1, artifact: &str) -> ValidatedArtifactManifestV2 {
    let original = cell_support::request(publication, owner, candidate, &[]);
    let mut manifest = original.admission.validated_manifest.manifest;
    manifest.artifact_id = id(artifact);
    let request = publication.request_payload_at(owner, manifest, original.payload,
        attempt(owner, &format!("publish:{artifact}")));
    let manifest = request.admission.validated_manifest.clone();
    PreparedCellHeadPublicationV1::prepare(candidate, &cell_support::source(), request).fixture()
        .publish(owner, /*now*/ 50).fixture();
    manifest
}
