//! Real owner transactions with explicitly synthetic numeric tensors and keys.
use codex_hepta_agentd::*;
use codex_hepta_learning_artifacts::*;
use codex_hepta_neuron::*;
use codex_hepta_types::{Digest32, Generation};
use ed25519_dalek::{Signer, SigningKey};

use crate::TestResult;
use crate::cell_support::{self, digest, id};
use crate::support::{PublicationAttempt, PublicationFixture};

pub const Q: i64 = 1 << 24;
pub const LIVE_MS: u64 = 600_000;

pub fn milliseconds() -> TestResult<u64> {
    Ok(u64::try_from(std::time::SystemTime::now()
        .duration_since(std::time::UNIX_EPOCH)?.as_millis())?)
}

pub fn live_publication(now: u64) -> TestResult<(PublicationFixture, LearningArtifactOwnerService)> {
    let mut publication = PublicationFixture::new(id("fixture:producer"));
    for signer in publication.config.trust.writer_signers.iter_mut()
        .chain(&mut publication.config.trust.head_signers)
    { signer.expires_at = now + LIVE_MS; }
    publication.config.now = now;
    publication.config.writer_lease.issued_at = now;
    publication.config.writer_lease.expires_at = now + LIVE_MS;
    publication.config.writer_lease.signature = SigningKey::from_bytes(&[9; 32])
        .sign(&publication.config.writer_lease.signing_bytes()).to_bytes();
    let owner = LearningArtifactOwnerService::open(publication.config.clone())?;
    Ok((publication, owner))
}

pub fn publication_request(publication: &PublicationFixture, owner: &LearningArtifactOwnerService,
    manifest: LearningArtifactManifestV2, payload: Vec<u8>, now: u64)
    -> TestResult<LearningArtifactPublishRequestV1>
{
    let mut request = publication.request_payload_at(owner, manifest.clone(), payload,
        PublicationAttempt {
            operation_id: id(&format!("publish:{}", manifest.artifact_id)),
            registry_generation: Generation::new(owner.registry().records().len() as u64 + 1)?, now,
        });
    request.signed_current_head.witness.expires_at = now + LIVE_MS;
    request.signed_current_head.signature = SigningKey::from_bytes(&[9; 32])
        .sign(&request.signed_current_head.signing_bytes()).to_bytes();
    Ok(request)
}

pub fn parameters(publication: &PublicationFixture, owner: &mut LearningArtifactOwnerService,
    name: &str, value: &NativeQ24AffineV1, now: u64, expires_at: u64) -> TestResult<ValidatedArtifactManifestV2>
{
    let manifest = LearningArtifactManifestV2 {
        artifact_id: id(&format!("artifact:native-q24-{name}")),
        kind: match value.role() { NativeQ24AffineRoleV1::Base => ArtifactKind::Model,
            NativeQ24AffineRoleV1::Adapter => ArtifactKind::Parameters },
        generation: Generation::new(/*value*/ 1)?, provenance_mode: ProvenanceModeV1::DatasetDerived,
        source_dataset_digests: vec![digest(&format!("fixture:{name}-dataset"))],
        lineage_digests: vec![value.payload_digest(), native_q24_encoder_law_v1()],
        predecessor_ids: vec![], rollback_predecessor: None,
        bytes_digest: value.payload_digest(), encoded_size_bytes: value.payload().len() as u64,
        training_code_digest: digest("fixture:two-affine-code"),
        runtime_tuple_digest: digest("fixture:parameter-manifest-runtime"),
        device_profile_digest: digest("fixture:parameter-manifest-host"),
        objective_class_digest: digest("fixture:declared-affine-objective"),
        compatibility_digest: value.payload_digest(), schema_profile_digest: native_q24_affine_schema_v1(),
        normalization_digest: native_q24_encoder_law_v1(), producer_id: id("fixture:producer"),
        created_at: now, expires_at,
    };
    let request = publication_request(publication, owner, manifest, value.payload().to_vec(), now)?;
    let actual = request.admission.validated_manifest.clone();
    value.publish(owner, request, now)?;
    Ok(actual)
}

pub fn reference(manifest: &ValidatedArtifactManifestV2) -> CasArtifactRefV1 {
    CasArtifactRefV1 {
        artifact_id: manifest.manifest.artifact_id.clone(), content_digest: manifest.manifest.bytes_digest,
        manifest_digest: manifest.manifest_digest, compatibility_digest: manifest.manifest.compatibility_digest,
        encoded_size_bytes: manifest.manifest.encoded_size_bytes,
    }
}

pub fn initial_head(encoder: Digest32) -> TestResult<CellHeadV1> {
    let cell = id("cell:native-q24");
    let generation = Generation::new(/*value*/ 7)?;
    let weights = vec![0; 4];
    let bias = vec![0, 0, Q / 8, Q / 4];
    let head_digest = canonical_cell_head_digest_v1(&cell, generation, encoder, /*input_width*/ 1, /*action_width*/ 2,
        &weights, &bias, Q / 2);
    Ok(CellHeadV1::new(cell, generation, encoder, head_digest, /*input_width*/ 1, /*action_width*/ 2, weights, bias, Q / 2)?)
}

pub fn publish_head(publication: &PublicationFixture, owner: &mut LearningArtifactOwnerService,
    source: &CellHeadV1, now: u64, expires_at: u64)
    -> TestResult<(CellHeadRidgeCandidateV1, ValidatedArtifactManifestV2)>
{
    // Each successor has its own true prior and freshly constructed fixture
    // rows. No historical statistics or feature generation is relabeled.
    let contract = cell_head_direct_q24_contract_v1(source, vec![id("left"), id("right")], Q)?;
    let declaration = CellHeadLearningDeclarationV1 {
        semantic_owner_record_digest: digest("fixture:explicit-q24-head-declaration"),
        source_head_digest: source.head_digest(), contract: contract.clone(),
    };
    let statistics = HeadStatisticsV1::from_rows(contract.clone(), &[
        HeadTrainingRowV1 { sample_id: digest("fixture:q24-left"), features_q24: vec![-Q],
            targets_q24: vec![Q, 0] },
        HeadTrainingRowV1 { sample_id: digest("fixture:q24-right"), features_q24: vec![Q],
            targets_q24: vec![0, Q] },
    ])?;
    let candidate = propose_cell_head_ridge_v1(source, &declaration, &statistics, Q, 8 * Q as u64)?;
    let payload = encode_cell_head_ridge_payload_v1(&candidate)?;
    let manifest = LearningArtifactManifestV2 {
        artifact_id: id(&format!("artifact:native-q24-head-{}", candidate.head().generation().get())),
        kind: ArtifactKind::Policy, generation: candidate.head().generation(),
        provenance_mode: ProvenanceModeV1::DatasetDerived,
        source_dataset_digests: vec![cell_support::source().dataset_digest],
        lineage_digests: vec![candidate.candidate_digest(), candidate.solution().statistics_digest,
            candidate.head().head_digest(), declaration.semantic_owner_record_digest,
            declaration.source_head_digest, contract.encoder_digest, contract.digest()?,
            cell_support::source().binding_digest()],
        predecessor_ids: vec![], rollback_predecessor: None,
        bytes_digest: Digest32::of_bytes(&payload), encoded_size_bytes: payload.len() as u64,
        training_code_digest: digest("fixture:head-code"), runtime_tuple_digest: digest("fixture:head-runtime"),
        device_profile_digest: digest("fixture:head-host"), objective_class_digest: contract.objective_digest,
        compatibility_digest: contract.digest()?, schema_profile_digest: cell_head_ridge_payload_schema_v1(),
        normalization_digest: contract.normalization_digest, producer_id: id("fixture:producer"),
        created_at: now, expires_at,
    };
    let request = publication_request(publication, owner, manifest, payload, now)?;
    let actual = request.admission.validated_manifest.clone();
    PreparedCellHeadPublicationV1::prepare(&candidate, &cell_support::source(), request)?
        .publish(owner, now)?;
    Ok((candidate, actual))
}

pub fn append_bundle(owner: &mut CellParameterBundleOwnerV1, source: &CellHeadV1,
    base: &ValidatedArtifactManifestV2, adapter: &ValidatedArtifactManifestV2,
    head: &ValidatedArtifactManifestV2) -> TestResult<()> {
    let previous = owner.current().cloned();
    let sequence = previous.as_ref().map_or(/*default*/ 1, |bundle| bundle.identity.generation.get() + 1);
    let base_ref = reference(base);
    let adapter_ref = reference(adapter);
    let head_ref = reference(head);
    let inherited = previous.is_some();
    let mut bundle = CellParameterBundleV1 {
        bundle_id: id(&format!("bundle:native-q24-{sequence}")),
        identity: CellIdentityV1 { cell_id: source.cell_id().clone(),
            child_id: id(&format!("child:native-q24-{sequence}")), generation: Generation::new(sequence)?,
            scope_digest: owner.scope_digest(), lineage_digest: Digest32::ZERO },
        parent_predecessor: previous.as_ref().map(|bundle| CellBundlePredecessorV1 {
            bundle_id: bundle.bundle_id.clone(), bundle_digest: bundle.bundle_digest,
            generation: bundle.identity.generation, lineage_digest: bundle.identity.lineage_digest,
        }),
        shared_base: base_ref.clone(),
        adapter: CellComponentRefV1 { component_id: id("component:native-q24-adapter"),
            mode: if inherited { CellComponentModeV1::Cloned } else { CellComponentModeV1::Reinitialized },
            artifact: adapter_ref.clone(), source_artifact_digest: inherited.then_some(adapter_ref.content_digest),
            compatibility_digest: adapter_ref.compatibility_digest },
        head: CellComponentRefV1 { component_id: id("component:native-q24-head"),
            mode: CellComponentModeV1::Reinitialized, artifact: head_ref.clone(),
            source_artifact_digest: None, compatibility_digest: head_ref.compatibility_digest },
        state_schema_digest: digest("fixture:q24-state-schema"),
        optimizer_lineage_digest: digest("fixture:q24-optimizer"),
        artifact_manifest: CellArtifactManifestV1::from_entries(
            id(&format!("manifest:native-q24-{sequence}")), vec![base_ref, adapter_ref, head_ref])?,
        rollback_target: None, bundle_digest: Digest32::ZERO,
    };
    bundle.seal()?;
    owner.append(owner.head_digest(), bundle)?;
    Ok(())
}
