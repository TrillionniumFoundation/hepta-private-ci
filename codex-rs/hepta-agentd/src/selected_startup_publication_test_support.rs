//! Original Artifact writer publication; synthetic fixture signatures only.
use super::*;
use codex_hepta_bellman_operator::TabularOperatorArtifactV1;
use codex_hepta_bellman_operator::encode_tabular_payload_v1;
use codex_hepta_learning_artifacts::*;
use codex_hepta_types::Generation;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use pretty_assertions::assert_eq;
use serde_json::Value;
use serde_json::json;

pub(super) struct Published {
    pub descriptor: Value,
    pub rich: LearningArtifactManifestV2,
    pub manifest: ArtifactManifest,
    pub receipt: RegistrySnapshotReceipt,
    pub snapshot: std::path::PathBuf,
    pub payload: std::path::PathBuf,
    pub frontier: SignedDatasetWithdrawalFrontierV1,
}

fn key() -> SigningKey {
    SigningKey::from_bytes(&[9; 32])
}

pub(super) fn sign_frontier(
    registry: &DatasetWithdrawalRegistry,
    previous: Option<&SignedDatasetWithdrawalFrontierV1>,
    now: u64,
) -> TestResult<SignedDatasetWithdrawalFrontierV1> {
    let mut value = SignedDatasetWithdrawalFrontierV1 {
        registry_id: id("process.registry"),
        withdrawal_scope_digest: registry.scope_digest().ok_or("original scope")?,
        storage_binding: digest("artifact.storage"),
        statement_sequence: previous.map_or(1, |v| v.statement_sequence + 1),
        predecessor_statement_digest: previous.map_or(
            Digest32::ZERO,
            SignedDatasetWithdrawalFrontierV1::statement_digest,
        ),
        records: registry.snapshot().records().len() as u64,
        withdrawal_head_digest: registry.head_digest(),
        signer_id: id("process.signer"),
        signing_key_digest: Digest32::of_bytes(&key().verifying_key().to_bytes()),
        authority_epoch: 1,
        issued_at: now,
        signature: [0; 64],
    };
    value.signature = key().sign(&value.signing_bytes()).to_bytes();
    Ok(value)
}

fn publish(
    service: &mut LearningArtifactOwnerService,
    model: &TabularOperatorArtifactV1,
    predecessor_id: Option<codex_hepta_types::StableId>,
) -> TestResult<(LearningArtifactManifestV2, SignedCurrentArtifactHeadV1)> {
    let now = evaluation::clock()?.ledger_unix_millis();
    let payload = encode_tabular_payload_v1(model)?;
    let rich = LearningArtifactManifestV2 {
        artifact_id: model.artifact_id.clone(),
        kind: ArtifactKind::Policy,
        generation: model.generation,
        provenance_mode: ProvenanceModeV1::DatasetDerived,
        source_dataset_digests: vec![model.dataset_digest],
        lineage_digests: vec![model.training_profile_digest],
        predecessor_ids: predecessor_id.clone().into_iter().collect(),
        rollback_predecessor: predecessor_id.clone(),
        bytes_digest: Digest32::of_bytes(&payload),
        encoded_size_bytes: payload.len().try_into()?,
        training_code_digest: model.training_profile_digest,
        runtime_tuple_digest: digest("startup.actual-tabular-runtime"),
        device_profile_digest: digest("startup.cpu-profile"),
        objective_class_digest: model.objective_digest,
        compatibility_digest: digest("ranker-consumer-v1"),
        schema_profile_digest: digest("startup.tabular-schema"),
        normalization_digest: digest("startup.tabular-normalization"),
        producer_id: model.producer_id.clone(),
        created_at: now,
        expires_at: now + 30_000,
    };
    let predecessor = service.registry().snapshot().head_digest;
    let admission = admit_manifest_at_withdrawal_head_v3(
        service.withdrawal_registry(),
        service.withdrawal_registry().head_digest(),
        rich.clone(),
        now,
    )?;
    let operation = id(&format!("startup.publish-{}", model.generation.get()));
    let preview = ArtifactPublicationTransactionV1::begin(
        operation.clone(),
        admission.clone(),
        service.withdrawal_registry(),
        service.registry(),
        predecessor,
        now,
    )?;
    let mut staged = service.registry().clone();
    staged.append(ArtifactEvent::Register {
        event_id: id(&format!(
            "artifact-publication:{}",
            preview.intent().intent_digest
        )),
        manifest: ArtifactManifest {
            artifact_id: rich.artifact_id.clone(),
            kind: rich.kind,
            generation: rich.generation,
            predecessor_id,
            content_digest: rich.bytes_digest,
            objective_digest: rich.objective_class_digest,
            support_digest: admission.validated_manifest.manifest_digest,
            producer_id: rich.producer_id.clone(),
            compatibility_digest: rich.compatibility_digest,
            encoded_size_bytes: rich.encoded_size_bytes,
        },
    })?;
    let mut current = SignedCurrentArtifactHeadV1 {
        withdrawal_scope_digest: service
            .withdrawal_registry()
            .scope_digest()
            .ok_or("original scope")?,
        binding: digest("artifact.storage"),
        witness: RegistryHeadWitnessV1 {
            registry_id: id("process.registry"),
            generation: Generation::new(staged.records().len().try_into()?)?,
            head_digest: staged.snapshot().head_digest,
            predecessor_head_digest: predecessor,
            authority_epoch: 1,
            signer_id: id("process.signer"),
            signing_key_digest: Digest32::of_bytes(&key().verifying_key().to_bytes()),
            issued_at: now,
            expires_at: now + 30_000,
        },
        signature: [0; 64],
    };
    current.signature = key().sign(&current.signing_bytes()).to_bytes();
    let receipt = service.publish(LearningArtifactPublishRequestV1 {
        operation_id: operation,
        admission,
        payload,
        signed_current_head: current.clone(),
        expected_registry_predecessor_head: predecessor,
        now,
    })?;
    assert_eq!(receipt.registry_head_digest, current.witness.head_digest);
    Ok((rich, current))
}

pub(super) fn prepare(
    root: &Path,
    identity: &crate::AgentdIdentity,
    baseline: &TabularOperatorArtifactV1,
    candidate: &TabularOperatorArtifactV1,
) -> TestResult<Published> {
    let now = evaluation::clock()?.ledger_unix_millis();
    let mut descriptor =
        crate::shared_terminal_process_artifacts::tests::descriptor(root, identity, now);
    let input = root.join("artifact-genesis.json");
    let pin = claims::save(&input, &descriptor)?;
    let mut service = crate::load_shared_terminal_artifact_owner_v1(&input, pin, identity)?;
    publish(&mut service, baseline, None)?;
    let (rich, current) = publish(&mut service, candidate, Some(baseline.artifact_id.clone()))?;
    let payload = root.join("selected-policy.payload");
    write_candidate_payload(
        CreateOnlyArtifactFile::create(&payload)?,
        service.registry(),
        &candidate.artifact_id,
        &encode_tabular_payload_v1(candidate)?,
    )?;
    let snapshot = root.join("selected-policy.registry");
    let receipt = write_registry_snapshot(
        CreateOnlyArtifactFile::create(&snapshot)?,
        service.registry(),
        digest("artifact.storage"),
    )?;
    let manifest = service
        .registry()
        .manifest(&candidate.artifact_id)
        .ok_or("published candidate")?
        .clone();
    assert_ne!(manifest.support_digest, candidate.dataset_digest);
    let frontier = sign_frontier(
        service.withdrawal_registry(),
        None,
        evaluation::clock()?.ledger_unix_millis(),
    )?;
    descriptor["recovery"] =
        json!({"mode":"resume","current":claims::owner_claim(current.wire())?});
    drop(service);
    Ok(Published {
        descriptor,
        rich,
        manifest,
        receipt,
        snapshot,
        payload,
        frontier,
    })
}
