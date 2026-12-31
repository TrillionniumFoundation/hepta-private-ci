//! Real signed artifact/bundle/semantic owners at the actual host clock.
//! Initial weights/components/signing keys are explicit numerical fixtures.
use codex_hepta_agentd::*;
use codex_hepta_learning_artifacts::*;
use codex_hepta_neuron::*;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;

use crate::TestResult;
use crate::cell_support;
use crate::cell_support::{digest, id};
use crate::selection_support::SelectionFixture;
use crate::support::{FixtureValue, PublicationAttempt, PublicationFixture};

pub const Q: i64 = 1 << 24;
const LIVE_MS: u64 = 600_000;

pub struct NativeCellArtifacts {
    pub publication: PublicationFixture,
    pub artifacts: LearningArtifactOwnerService,
    pub bundles: CellParameterBundleOwnerV1,
    pub head: LoadedPublishedCellHeadV1,
    pub semantics: LoadedCellHeadSemanticRecordV1,
    pub selection: SelectionFixture,
    pub signed: SignedArtifactSelectionV1,
    pub candidate: CellHeadRidgeCandidateV1,
}

impl NativeCellArtifacts {
    pub fn new() -> TestResult<Self> {
        let now = milliseconds()?;
        let mut publication = PublicationFixture::new(id("fixture:producer"));
        // Same explicitly local fixture signer as PublicationFixture, with
        // valid real-time windows; no production trust or owner is substituted.
        for signer in publication.config.trust.writer_signers.iter_mut()
            .chain(&mut publication.config.trust.head_signers)
        {
            signer.expires_at = now + LIVE_MS;
        }
        publication.config.now = now;
        publication.config.writer_lease.issued_at = now;
        publication.config.writer_lease.expires_at = now + LIVE_MS;
        publication.config.writer_lease.signature = SigningKey::from_bytes(&[9; 32])
            .sign(&publication.config.writer_lease.signing_bytes()).to_bytes();
        let mut artifacts = LearningArtifactOwnerService::open(publication.config.clone())?;
        let base = component(&publication, &mut artifacts, "base", ArtifactKind::Model, now)?;
        let adapter = component(&publication, &mut artifacts, "adapter", ArtifactKind::Parameters, now)?;
        let (source, mut declaration, _) = cell_support::learning_inputs();
        declaration.contract = cell_head_direct_q24_contract_v1(
            &source, declaration.contract.action_ids.clone(), Q,
        )?;
        let rows = [
            HeadTrainingRowV1 { sample_id: digest("fixture:left"), features_q24: vec![-Q], targets_q24: vec![Q, 0] },
            HeadTrainingRowV1 { sample_id: digest("fixture:right"), features_q24: vec![Q], targets_q24: vec![0, Q] },
        ];
        let statistics = HeadStatisticsV1::from_rows(declaration.contract.clone(), &rows)?;
        let candidate = propose_cell_head_ridge_v1(&source, &declaration, &statistics, Q, 8 * Q as u64)?;
        let payload = encode_cell_head_ridge_payload_v1(&candidate)?;
        let contract = &candidate.declaration().contract;
        let manifest = LearningArtifactManifestV2 {
            artifact_id: id("artifact:native-cell-head"), kind: ArtifactKind::Policy,
            generation: candidate.head().generation(), provenance_mode: ProvenanceModeV1::DatasetDerived,
            source_dataset_digests: vec![cell_support::source().dataset_digest],
            lineage_digests: vec![candidate.candidate_digest(), candidate.solution().statistics_digest,
                candidate.head().head_digest(), declaration.semantic_owner_record_digest,
                declaration.source_head_digest, contract.encoder_digest, contract.digest()?,
                cell_support::source().binding_digest()],
            predecessor_ids: vec![], rollback_predecessor: None,
            bytes_digest: Digest32::of_bytes(&payload), encoded_size_bytes: payload.len() as u64,
            training_code_digest: digest("fixture:code"), runtime_tuple_digest: digest("fixture:runtime"),
            device_profile_digest: digest("fixture:host"), objective_class_digest: contract.objective_digest,
            compatibility_digest: contract.digest()?, schema_profile_digest: cell_head_ridge_payload_schema_v1(),
            normalization_digest: contract.normalization_digest, producer_id: id("fixture:producer"),
            created_at: now, expires_at: now + LIVE_MS,
        };
        let request = publication_request(&publication, &artifacts, manifest, payload, now);
        let head_manifest = request.admission.validated_manifest.clone();
        PreparedCellHeadPublicationV1::prepare(&candidate, &cell_support::source(), request)?
            .publish(&mut artifacts, now)?;
        let mut bundles = CellParameterBundleOwnerV1::new(digest("fixture:bundle-scope"))?;
        let head_ref = reference(&head_manifest);
        let mut bundle = CellParameterBundleV1 {
            bundle_id: id("bundle:native-cell"), identity: CellIdentityV1 {
                cell_id: candidate.head().cell_id().clone(), child_id: id("child:native-cell"),
                generation: Generation::new(1)?, scope_digest: bundles.scope_digest(), lineage_digest: Digest32::ZERO,
            },
            parent_predecessor: None, shared_base: base.clone(),
            adapter: CellComponentRefV1 {
                component_id: id("component:adapter"), mode: CellComponentModeV1::Reinitialized,
                artifact: adapter.clone(), source_artifact_digest: None, compatibility_digest: digest("fixture:adapter-compat"),
            },
            head: CellComponentRefV1 {
                component_id: id("component:head"), mode: CellComponentModeV1::Reinitialized,
                artifact: head_ref.clone(), source_artifact_digest: None, compatibility_digest: digest("fixture:head-compat"),
            },
            state_schema_digest: digest("fixture:state-schema"), optimizer_lineage_digest: digest("fixture:optimizer"),
            artifact_manifest: CellArtifactManifestV1::from_entries(id("manifest:native-cell-bundle"),
                vec![base, adapter, head_ref])?,
            rollback_target: None, bundle_digest: Digest32::ZERO,
        };
        bundle.seal()?;
        bundles.append(Digest32::ZERO, bundle)?;
        let files = publication.files_for_payload_at(&artifacts, &head_manifest.manifest.artifact_id,
            head_manifest.manifest.bytes_digest, now);
        let mut head = LoadedPublishedCellHeadV1::load(&artifacts, files.0, files.1,
            head_manifest, &cell_support::source(), now)?;
        let semantic = PreparedCellHeadSemanticRecordV1::declare(&artifacts, &bundles, &mut head,
            id("fixture:producer"), declaration.contract.action_ids.clone(), Q, now)?;
        let payload = semantic.payload().to_vec();
        let manifest = LearningArtifactManifestV2 {
            artifact_id: id("artifact:native-cell-semantics"), kind: ArtifactKind::Parameters,
            generation: semantic.contract().generation, provenance_mode: ProvenanceModeV1::DatasetDerived,
            source_dataset_digests: semantic.source_dataset_digests().to_vec(),
            lineage_digests: semantic.required_lineage_digests().to_vec(),
            predecessor_ids: vec![], rollback_predecessor: None,
            bytes_digest: Digest32::of_bytes(&payload), encoded_size_bytes: payload.len() as u64,
            training_code_digest: digest("fixture:semantic-code"), runtime_tuple_digest: digest("fixture:semantic-runtime"),
            device_profile_digest: digest("fixture:semantic-host"), objective_class_digest: semantic.contract().objective_digest,
            compatibility_digest: semantic.contract().digest()?, schema_profile_digest: cell_head_semantic_record_schema_v1(),
            normalization_digest: semantic.contract().normalization_digest, producer_id: id("fixture:producer"),
            created_at: now, expires_at: now + LIVE_MS,
        };
        let request = publication_request(&publication, &artifacts, manifest, payload, now);
        semantic.publish(&mut artifacts, &bundles, &mut head, request, now)?;
        let mut selection = SelectionFixture::new(&publication.config.trust);
        selection.trust.selectors[0].expires_at = now + LIVE_MS;
        selection.verifier = ArtifactSelectionVerifierV1::new(
            selection.trust.clone(), &publication.config.trust,
        )?;
        let semantic_id = id("artifact:native-cell-semantics");
        let signed = selection.sign(&artifacts, &semantic_id, now, now + LIVE_MS);
        let files = publication.files_for_payload_at(&artifacts, &semantic_id,
            Digest32::of_bytes(semantic.payload()), now);
        let semantics = LoadedCellHeadSemanticRecordV1::load(&artifacts, &bundles, &mut head,
            (&selection.verifier, &signed), files, now)?;
        Ok(Self { publication, artifacts, bundles, head, semantics, selection, signed, candidate })
    }

    pub fn strict_host(&mut self, config: CellHeadObservationHostConfigV1) -> TestResult<CellHeadObservationHostV1<'_>> {
        Ok(CellHeadObservationHostV1::new_strict_q24(&self.artifacts, &self.bundles,
            (&mut self.head, &mut self.semantics), (&self.selection.verifier, &self.signed), config)?)
    }

    pub fn dual_host(&mut self, config: CellHeadObservationHostConfigV1) -> TestResult<CellHeadObservationHostV1<'_>> {
        Ok(CellHeadObservationHostV1::new_dual_q24(&self.artifacts, &self.bundles,
            (&mut self.head, &mut self.semantics), (&self.selection.verifier, &self.signed), config)?)
    }

    pub fn host(&mut self, config: CellHeadObservationHostConfigV1) -> TestResult<CellHeadObservationHostV1<'_>> {
        Ok(CellHeadObservationHostV1::new(&self.artifacts, &self.bundles,
            (&mut self.head, &mut self.semantics), (&self.selection.verifier, &self.signed), config)?)
    }
}

pub fn milliseconds() -> TestResult<u64> {
    Ok(u64::try_from(std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH)?.as_millis())?)
}
pub fn seconds() -> TestResult<i64> { Ok(i64::try_from(milliseconds()? / 1000)?) }

fn publication_request(
    publication: &PublicationFixture,
    owner: &LearningArtifactOwnerService,
    manifest: LearningArtifactManifestV2,
    payload: Vec<u8>,
    now: u64,
) -> LearningArtifactPublishRequestV1 {
    let operation = format!("publish:{}", manifest.artifact_id);
    let mut request = publication.request_payload_at(owner, manifest, payload, PublicationAttempt {
        operation_id: id(&operation),
        registry_generation: Generation::new(owner.registry().records().len() as u64 + 1).fixture(), now,
    });
    request.signed_current_head.witness.expires_at = now + LIVE_MS;
    request.signed_current_head.signature = SigningKey::from_bytes(&[9; 32])
        .sign(&request.signed_current_head.signing_bytes()).to_bytes();
    request
}

fn reference(manifest: &ValidatedArtifactManifestV2) -> CasArtifactRefV1 {
    CasArtifactRefV1 {
        artifact_id: manifest.manifest.artifact_id.clone(), content_digest: manifest.manifest.bytes_digest,
        manifest_digest: manifest.manifest_digest, compatibility_digest: manifest.manifest.compatibility_digest,
        encoded_size_bytes: manifest.manifest.encoded_size_bytes,
    }
}

fn component(
    publication: &PublicationFixture, owner: &mut LearningArtifactOwnerService,
    name: &str, kind: ArtifactKind, now: u64,
) -> TestResult<CasArtifactRefV1> {
    let payload = format!("explicit fixture {name}").into_bytes();
    let manifest = LearningArtifactManifestV2 {
        artifact_id: id(&format!("artifact:native-cell-{name}")), kind, generation: Generation::new(1)?,
        provenance_mode: ProvenanceModeV1::DatasetIndependent, source_dataset_digests: vec![],
        lineage_digests: vec![digest(&format!("fixture:{name}-lineage"))],
        predecessor_ids: vec![], rollback_predecessor: None,
        bytes_digest: Digest32::of_bytes(&payload), encoded_size_bytes: payload.len() as u64,
        training_code_digest: digest("fixture:component-code"), runtime_tuple_digest: digest("fixture:component-runtime"),
        device_profile_digest: digest("fixture:component-host"), objective_class_digest: digest("fixture:component-objective"),
        compatibility_digest: digest(&format!("fixture:{name}-compat")), schema_profile_digest: digest("fixture:component-schema"),
        normalization_digest: digest("fixture:component-units"), producer_id: id("fixture:producer"),
        created_at: now, expires_at: now + LIVE_MS,
    };
    let request = publication_request(publication, owner, manifest, payload, now);
    let result = reference(&request.admission.validated_manifest);
    owner.publish(request)?;
    Ok(result)
}
