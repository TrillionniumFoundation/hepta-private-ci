//! Actual signed owners reject unqualified capsule provenance and owner mismatch.
//! Child of current_artifact_replay_source_tests, using its real owner fixtures.
use super::*;
use crate::population_capsule_source::PopulationCapsulePublicationV1;
use crate::population_capsule_source::PopulationCapsuleSourceErrorV1;
use crate::population_capsule_source::validate_population_capsule_publication;

fn authored_source(
    c: &Context,
    name: &str,
) -> TestResult<(
    LearningArtifactOwnerService,
    CurrentArtifactReplaySourceV1,
    LearningArtifactManifestV2,
)> {
    let now = c.clock.now_unix_ms()? / 1000;
    let publisher = publisher::Publisher::new(&c.root.join(name), now)?;
    let mut owner = LearningArtifactOwnerService::open(publisher.config.clone())?;
    // A new authored literal genuinely has no training data. No historical
    // capsule, trained weights, source digest or Dataset is relabelled here.
    let payload =
        b"new authored constant model; no fit; not a qualified population capsule".to_vec();
    let manifest = LearningArtifactManifestV2 {
        artifact_id: id(name),
        kind: ArtifactKind::Model,
        generation: Generation::new(1)?,
        provenance_mode: ProvenanceModeV1::DatasetIndependent,
        source_dataset_digests: vec![],
        lineage_digests: vec![digest("authored literal constructor")],
        predecessor_ids: vec![],
        rollback_predecessor: None,
        bytes_digest: Digest32::of_bytes(&payload),
        encoded_size_bytes: payload.len() as u64,
        training_code_digest: digest("no training code"),
        runtime_tuple_digest: digest("native owner test"),
        device_profile_digest: digest("host"),
        objective_class_digest: digest("literal fixture"),
        compatibility_digest: digest("literal fixture"),
        schema_profile_digest: digest("literal fixture"),
        normalization_digest: digest("none"),
        producer_id: publisher.config.writer_lease.producer_id.clone(),
        created_at: now,
        expires_at: now + 60,
    };
    let request = publisher.request(
        &owner,
        &format!("publish-{name}"),
        manifest.clone(),
        payload,
        now,
    )?;
    let head = request.signed_current_head.clone();
    owner.publish(request)?;
    let current = owner.current_registry_view(now)?;
    let spec = PinnedCandidateSpec {
        registry_receipt: current.receipt(),
        manifest: current
            .registry()
            .manifest(&id(name))
            .ok_or("constant model")?
            .clone(),
    };
    let root = &publisher.config.root;
    let registry = File::open(root.join("registries").join(format!(
        "{}-{}.snapshot",
        spec.registry_receipt.head_digest, spec.registry_receipt.file_digest
    )))?;
    let content = File::open(root.join("payloads").join(format!(
        "{}-{}.bin",
        spec.manifest.artifact_id, spec.manifest.content_digest
    )))?;
    let loaded = load_pinned_candidate(registry, content, spec)?;
    let reader = ArtifactOwnerCurrentReaderV1::open_existing(
        root,
        publisher.config.trust.clone(),
        head,
        now,
    )?;
    Ok((
        owner,
        CurrentArtifactReplaySourceV1::new(reader, loaded),
        manifest,
    ))
}

#[tokio::test]
async fn actual_current_literal_model_does_not_acquire_population_training_provenance() -> TestResult
{
    let c = Context::new()?;
    let memory = c.initialize().await?;
    let (request, usage) = granted(&c, &memory).await?;
    let (owner, mut source, manifest) = authored_source(&c, "literal-model")?;
    let publication = PopulationCapsulePublicationV1 {
        manifest,
        predecessors: vec![],
        sources: vec![usage.clone()],
    };
    let result = memory
        .with_current_replay_sources_v1(
            &request.consumer,
            &request.purpose,
            &[usage],
            artifact_replay_budget(),
            |live| -> TestResult<_> {
                Ok(source.with_current_source(live, |entry| {
                    assert!(!entry.payload().is_empty());
                    assert!(matches!(
                        validate_population_capsule_publication(entry, &owner, &publication),
                        Err(PopulationCapsuleSourceErrorV1::Binding(
                            "registered DatasetDerived model required"
                        ))
                    ));
                })?)
            },
        )
        .await?;
    result.source_postcheck?;
    result.outcome?.source_postcheck?;
    memory.close().await;
    Ok(())
}

#[tokio::test]
async fn a_different_real_owner_cannot_authenticate_the_pinned_source() -> TestResult {
    let c = Context::new()?;
    let memory = c.initialize().await?;
    let (request, usage) = granted(&c, &memory).await?;
    let (_owner, mut source, manifest) = authored_source(&c, "owner-first")?;
    let (other, _other_source, _other_manifest) = authored_source(&c, "owner-second")?;
    let publication = PopulationCapsulePublicationV1 {
        manifest,
        predecessors: vec![],
        sources: vec![usage.clone()],
    };
    let result = memory
        .with_current_replay_sources_v1(
            &request.consumer,
            &request.purpose,
            &[usage],
            artifact_replay_budget(),
            |live| -> TestResult<_> {
                Ok(source.with_current_source(live, |entry| {
                    assert!(matches!(
                        validate_population_capsule_publication(entry, &other, &publication),
                        Err(PopulationCapsuleSourceErrorV1::Binding(
                            "different Artifact owner observation"
                        ))
                    ));
                })?)
            },
        )
        .await?;
    result.source_postcheck?;
    result.outcome?.source_postcheck?;
    memory.close().await;
    Ok(())
}
