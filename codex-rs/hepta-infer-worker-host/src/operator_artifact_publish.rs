//! Publish a strict native completion using explicit fresh same-user authority.
use super::operator_action_sample::OperatorResult;
use super::operator_artifact_cli::ArtifactCommandContextV1;
use super::operator_artifact_cli::ArtifactCommandV1;
use super::operator_artifact_cli::pin;
use super::operator_artifact_cli::write_value;
use super::operator_artifact_owner::OperatorArtifactOwnerV1;
use super::operator_artifact_parent::read_with_owner;
use super::operator_artifact_record::PublicationRecordV1;
use super::operator_original_training::OriginalOperatorTrainingV1;
use super::operator_runtime_owners::new_operator_parent;
use codex_hepta_agentd::CellHeadPublicationPinsV1;
use codex_hepta_agentd::CellHeadPublicationSourceV1;
use codex_hepta_agentd::CompletedCellHeadPublicationV1;
use codex_hepta_learning_artifacts::ArtifactKind;
use codex_hepta_learning_artifacts::LearningArtifactManifestV2;
use codex_hepta_learning_artifacts::ProvenanceModeV1;
use codex_hepta_learning_artifacts::ValidatedArtifactManifestV2;
use codex_hepta_learning_artifacts::validate_artifact_manifest_v2;
use codex_hepta_memory::SharedReplayConsumerBudgetV1;
use codex_hepta_neuron::CellHeadTrainingErrorV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use serde_json::Value;
use serde_json::json;

fn original_genesis(
    context: &ArtifactCommandContextV1,
    training: &OriginalOperatorTrainingV1,
    now: u64,
    expires_at: u64,
    request: &ArtifactCommandV1,
) -> OperatorResult<ValidatedArtifactManifestV2> {
    let (configured, binding, _) = new_operator_parent(&context.config)?;
    if configured != training.inputs.parent
        || binding != training.inputs.binding
        || training.candidate.head().generation().get() != 2
    {
        return Err(
            "initial Artifact publication requires the exact original generation-one constructor"
                .into(),
        );
    }
    let bytes = training.inputs.parent.to_bytes()?;
    Ok(validate_artifact_manifest_v2(
        LearningArtifactManifestV2 {
            artifact_id: StableId::new("operator-original-genesis")?,
            kind: ArtifactKind::Policy,
            generation: training.inputs.parent.head().generation(),
            provenance_mode: ProvenanceModeV1::DatasetDerived,
            source_dataset_digests: vec![context.config_digest],
            lineage_digests: vec![context.config_digest, Digest32::of_bytes(&bytes)],
            predecessor_ids: Vec::new(),
            rollback_predecessor: None,
            bytes_digest: Digest32::of_bytes(&bytes),
            encoded_size_bytes: bytes.len() as u64,
            training_code_digest: Digest32::of_bytes(
                b"hepta.operator.explicit-uniform-genesis.no-fit.v1",
            ),
            runtime_tuple_digest: pin(request.runtime_tuple_sha256.as_deref())?,
            device_profile_digest: pin(request.device_profile_sha256.as_deref())?,
            objective_class_digest: context.config.profile.objective_class_digest.parse()?,
            compatibility_digest: training.inputs.binding.binding_digest,
            schema_profile_digest: Digest32::of_bytes(
                b"hepta.operator.original-genesis.manifest.v1",
            ),
            normalization_digest: training.inputs.binding.spec.source_profile_digest,
            producer_id: training.route.owners.training_owner_id.clone(),
            created_at: now,
            expires_at,
        },
        now,
    )?)
}

pub(crate) async fn publish(
    context: &ArtifactCommandContextV1,
    command: &ArtifactCommandV1,
    training: &mut OriginalOperatorTrainingV1,
) -> OperatorResult<Value> {
    let now = training.clock.now_unix_ms()? / 1000;
    let genesis = original_genesis(
        context,
        training,
        now,
        now.checked_add(240).ok_or("manifest expiry overflow")?,
        command,
    )?;
    let pins = CellHeadPublicationPinsV1 {
        artifact_id: StableId::new("operator-trained-generation-2")?,
        predecessor_artifact_id: genesis.manifest.artifact_id.clone(),
        predecessor_closure: vec![genesis.clone()],
        objective_class_digest: genesis.manifest.objective_class_digest,
        training_code_digest: pin(command.training_code_sha256.as_deref())?,
        runtime_tuple_digest: genesis.manifest.runtime_tuple_digest,
        device_profile_digest: genesis.manifest.device_profile_digest,
    };
    let owners = &training.owners;
    let actual = owners
        .memory
        .read_current_replay_uses(&owners.consumer, &training.target, &training.policy_ids)
        .await?;
    // Preview under actual original Replay, then release Memory before issuance.
    let preview = owners
        .memory
        .with_replay(
            &owners.consumer,
            &training.target,
            &training.rows,
            &actual,
            SharedReplayConsumerBudgetV1 {
                maximum_content_bytes: 4 * 1_048_576,
                maximum_elapsed_micros: 10_000_000,
            },
            |entry| {
                Ok::<_, CellHeadTrainingErrorV1>(CompletedCellHeadPublicationV1::read_completed(
                    &mut CellHeadPublicationSourceV1 {
                        journal: &mut training.journal,
                        request: &training.route.request,
                        replay: entry,
                    },
                    pins,
                ))
            },
        )
        .await?;
    write_value(
        &context.output,
        "publication-preview-boundary.json",
        &json!({
            "callback":match &preview.outcome { Ok(Ok(_))=>"completed-original-candidate".to_owned(),Ok(Err(e))=>format!("publication: {e:?}"),Err(e)=>format!("source: {e:?}") },
            "memory_postcheck":format!("{:?}",preview.source_postcheck)
        }),
    )?;
    let completed = preview.outcome??;
    preview.source_postcheck?;
    let (mut artifact, key) = OperatorArtifactOwnerV1::initialize(
        &context.config,
        &context.data,
        &context.custody,
        context.config_digest,
        &training.route.owners.training_owner_id,
        training.clock.now_unix_ms()? / 1000,
    )?;
    let genesis_request = artifact.request(
        &key,
        "operator-original-genesis-publication",
        genesis.manifest.clone(),
        training.inputs.parent.to_bytes()?,
        training.clock.now_unix_ms()? / 1000,
    )?;
    let genesis_ack = artifact.owner.publish(genesis_request)?;
    write_value(
        &context.output,
        "genesis-publication-ack.json",
        &json!({"actual_ack":format!("{genesis_ack:?}"),
        "baseline":"original explicit configured parent; no fit or activation","dataset":context.config_digest.to_string()}),
    )?;
    let signed = artifact.request(
        &key,
        "operator-original-trained-publication",
        completed.manifest(
            training.clock.now_unix_ms()? / 1000,
            genesis.manifest.expires_at,
        ),
        completed.payload().to_vec(),
        training.clock.now_unix_ms()? / 1000,
    )?;
    let original = PublicationRecordV1::encode(context.config_digest, &signed, &[genesis])?;
    let record_bytes = serde_json::to_vec(&original)?;
    // Original signatures and admission times are persisted before publication.
    // This descriptor grants nothing; pending/ambiguous custody refuses recovery.
    context
        .data
        .write_new("original-publication.json", &record_bytes)?;
    write_value(
        &context.output,
        "original-publication-descriptor.json",
        &json!({
            "sha256":Digest32::of_bytes(&record_bytes).to_string(),"signature_reconstructed_on_reopen":false,
            "private_signing_key_exported":false,"host_declared_build_device_pins":true
        }),
    )?;
    let head = signed.signed_current_head.clone();
    let boundary = owners
        .memory
        .with_replay(
            &owners.consumer,
            &training.target,
            &training.rows,
            &actual,
            SharedReplayConsumerBudgetV1 {
                maximum_content_bytes: 4 * 1_048_576,
                maximum_elapsed_micros: 10_000_000,
            },
            |entry| {
                Ok::<_, CellHeadTrainingErrorV1>(completed.publish(
                    &mut CellHeadPublicationSourceV1 {
                        journal: &mut training.journal,
                        request: &training.route.request,
                        replay: entry,
                    },
                    &mut artifact.owner,
                    signed,
                    training.clock.as_ref(),
                ))
            },
        )
        .await?;
    write_value(
        &context.output,
        "candidate-publication-boundary.json",
        &json!({
            "callback":match &boundary.outcome { Ok(Ok(v))=>format!("acknowledged: {:?}",v.receipt()),Ok(Err(e))=>format!("publication: {e:?}"),Err(e)=>format!("source: {e:?}") },
            "memory_postcheck":format!("{:?}",boundary.source_postcheck)
        }),
    )?;
    let published = boundary.outcome??;
    boundary.source_postcheck?;
    write_value(
        &context.output,
        "candidate-publication-ack.json",
        &json!({"actual_ack":format!("{:?}",published.receipt())}),
    )?;
    drop(published);
    artifact.acknowledge_original(&head, training.clock.now_unix_ms()? / 1000)?;
    drop(key);
    let warm = read_with_owner(
        context,
        training,
        &artifact,
        &original,
        head.witness.head_digest,
        Digest32::of_bytes(b"hepta.operator.original-publication.warm-parent-observation.v1"),
        "warm",
    )
    .await?;
    let selected = original.manifest.decode()?.manifest;
    Ok(
        json!({"schema":"hepta.operator.publish-completed-artifact.result.v1","status":"original_candidate_published_and_parent_checked",
        "publication_record_sha256":Digest32::of_bytes(&record_bytes).to_string(),
        "required_current_head":head.witness.head_digest.to_string(),
        "selected_artifact_id":selected.artifact_id.as_str(),"selected_cell_id":training.candidate.head().cell_id().as_str(),
        "selected_generation":training.candidate.head().generation().get(),"candidate_sha256":context.candidate_digest.to_string(),
        "warm_parent":warm,"actual_publications":artifact.owner.status(training.clock.now_unix_ms()?/1000).successful_requests,
        "terminal_publish_replays":0,"fresh_artifact_writer_issued":true,"original_source_or_model_grant_renewed":false,
        "original_signatures_retained":true,"independent_custody_frontier_retained":true,
        "provider_calls":0,"training_calls":0,"candidate_adopted":false,"independent_usefulness":false,"pouw":false}),
    )
}
