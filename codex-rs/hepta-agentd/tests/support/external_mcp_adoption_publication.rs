//! Actual candidate publication with the original observed dataset and source.
//! This exercises writer admission/CURRENT/ACK/cold load, not active adoption.
use codex_hepta_agentd::*;
use codex_hepta_learning_artifacts::*;
use codex_hepta_neuron::{SharedFeatureBatchV1, cell_head_ridge_payload_schema_v1};
use codex_hepta_infer_worker_host::ExternalMcpCellProposalV1;
use codex_hepta_types::Digest32;
use crate::{TestResult, external_live};
use crate::cell_support::{digest, id};
use crate::q24_artifacts::Q24Artifacts;
use crate::q24_publication::{self, LIVE_MS, milliseconds};

pub struct PublishedObservedHead {
    pub head: LoadedPublishedCellHeadV1,
    pub manifest: ValidatedArtifactManifestV2,
    pub source: CellHeadPublicationSourceV1,
}

pub async fn publish_and_readback(
    fixture: &mut Q24Artifacts,
    live: &external_live::ExternalLive,
    proposal: &ExternalMcpCellProposalV1,
    original_features: &SharedFeatureBatchV1,
) -> TestResult<PublishedObservedHead> {
    let prepared = proposal.prepared().ok_or("strict update retained no candidate")?;
    let candidate = prepared.candidate();
    let declaration = candidate.declaration();
    let contract = &declaration.contract;
    let source = proposal.publication_source();
    let payload = prepared.payload().to_vec();
    let now = milliseconds()?;
    let manifest = LearningArtifactManifestV2 {
        artifact_id: id("artifact:external-q24-observed-head"), kind: ArtifactKind::Policy,
        generation: candidate.head().generation(), provenance_mode: ProvenanceModeV1::DatasetDerived,
        source_dataset_digests: vec![source.dataset_digest],
        lineage_digests: vec![candidate.candidate_digest(), candidate.solution().statistics_digest,
            candidate.head().head_digest(), declaration.semantic_owner_record_digest,
            declaration.source_head_digest, contract.encoder_digest, contract.digest()?,
            source.binding_digest(), prepared.binding_digest(), proposal.trajectories().digest()],
        predecessor_ids: vec![fixture.head_manifest.manifest.artifact_id.clone()],
        rollback_predecessor: None,
        bytes_digest: Digest32::of_bytes(&payload), encoded_size_bytes: payload.len() as u64,
        training_code_digest: digest("fixture:actual-external-q24-strict-update"),
        runtime_tuple_digest: digest("fixture:actual-external-q24-update-runtime"),
        device_profile_digest: digest("fixture:actual-external-q24-update-host"),
        objective_class_digest: contract.objective_digest, compatibility_digest: contract.digest()?,
        schema_profile_digest: cell_head_ridge_payload_schema_v1(),
        normalization_digest: contract.normalization_digest, producer_id: id("fixture:producer"),
        created_at: now, expires_at: now + LIVE_MS,
    };
    let request = q24_publication::publication_request(
        &fixture.publication, &fixture.artifacts, manifest, payload, now,
    )?;
    let manifest = request.admission.validated_manifest.clone();
    for wrong_source in [
        CellHeadPublicationSourceV1 {
            dataset_digest: digest("fixture:unrelated-dataset"), source_use_digest: source.source_use_digest,
        },
        CellHeadPublicationSourceV1 {
            dataset_digest: source.dataset_digest, source_use_digest: digest("fixture:unrelated-use"),
        },
    ] {
        assert!(PreparedCellHeadPublicationV1::prepare_update(
            prepared, &wrong_source, request.clone(),
        ).is_err());
    }
    let publication = PreparedCellHeadPublicationV1::prepare_update(prepared, &source, request.clone())?;
    // Both existing adapters must bind the same real retained payload, original
    // trajectory dataset and statistics. Only one transaction is published.
    PreparedCellHeadPublicationV1::prepare_trajectories(candidate,
        std::slice::from_ref(proposal.trajectories()), &source, request)?;
    let registry_count = fixture.artifacts.registry().records().len();
    let bundle = fixture.bundles.current().ok_or("actual bundle")?.clone();
    proposal.revalidate_source(&live.store).await?;
    let receipt = publication.publish(&mut fixture.artifacts, milliseconds()?)?;
    std::assert_eq!(publication.acknowledged_receipt(&fixture.artifacts)?, Some(receipt));
    proposal.revalidate_source(&live.store).await?;
    let current = fixture.artifacts.current_artifact_view_v2(&manifest.manifest.artifact_id, milliseconds()?)?;
    std::assert_eq!(current.manifest(), &manifest);
    let files = fixture.publication.files_for_payload_at(&fixture.artifacts,
        &manifest.manifest.artifact_id, manifest.manifest.bytes_digest, milliseconds()?);
    let mut cold = LoadedPublishedCellHeadV1::load(&fixture.artifacts,
        files.0, files.1, manifest.clone(), &source, milliseconds()?)?;
    std::assert_eq!(cold.declaration(), declaration);
    // A new numeric generation is not an excuse to relabel the original batch.
    assert!(cold.predict(&fixture.artifacts, original_features, milliseconds()?).is_err());
    std::assert_eq!(fixture.artifacts.registry().records().len(), registry_count + 1);
    std::assert_eq!(fixture.bundles.current(), Some(&bundle));
    Ok(PublishedObservedHead { head: cold, manifest, source })
}
