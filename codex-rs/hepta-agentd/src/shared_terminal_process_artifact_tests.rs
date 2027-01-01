//! Synthetic signing fixtures exercise original publication and cold recovery.
use super::*;
use crate::intuition_policy::shared_terminal_runtime_tests::support::Fixture;
use crate::intuition_policy::shared_terminal_runtime_tests::support::WitnessMode;
use crate::intuition_policy::shared_terminal_runtime_tests::support::digest;
use crate::intuition_policy::shared_terminal_runtime_tests::support::id;
use codex_hepta_learning_artifacts::*;
use codex_hepta_types::Generation;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use serde_json::Value;
use serde_json::json;

fn hex(bytes: &[u8]) -> String {
    bytes.iter().map(|byte| format!("{byte:02x}")).collect()
}

fn release(fixture: Fixture) -> (tempfile::TempDir, AgentdIdentity) {
    (fixture.root, fixture.identity)
}

pub(crate) fn descriptor(root: &Path, identity: &AgentdIdentity, now: u64) -> Value {
    let artifact_root = root.join("process-artifacts");
    std::fs::create_dir(&artifact_root).expect("explicit empty artifact root");
    let withdrawals = DatasetWithdrawalRegistry::new_scoped(DatasetWithdrawalScopeV1 {
        authority_domain_id: id("process.authority"),
        registry_id: id("process.withdrawals"),
        scope_id: id("process.scope"),
    });
    let withdrawal_path = root.join("withdrawals.snapshot");
    let receipt = write_dataset_withdrawal_snapshot(
        CreateOnlyArtifactFile::create(&withdrawal_path).expect("new snapshot"),
        &withdrawals,
        digest("withdrawal.storage"),
    )
    .expect("real withdrawal snapshot");
    let scope = receipt.scope_digest;
    let key = SigningKey::from_bytes(&[9; 32]);
    let key_digest = Digest32::of_bytes(&key.verifying_key().to_bytes());
    let mut lease = SignedArtifactWriterLeaseV1 {
        lease_id: id("process.lease"),
        producer_id: id("process.producer"),
        registry_id: id("process.registry"),
        withdrawal_scope_digest: scope,
        signer_id: id("process.signer"),
        signing_key_digest: key_digest,
        authority_epoch: 1,
        lease_generation: 1,
        issued_at: now - 100,
        expires_at: now + 60_000,
        signature: [0; 64],
    };
    lease.signature = key.sign(&lease.signing_bytes()).to_bytes();
    let signer = json!({"signer_id":"process.signer","verifying_key":hex(&key.verifying_key().to_bytes()),
        "minimum_authority_epoch":1,"maximum_authority_epoch":1,
        "valid_from":now-1_000,"expires_at":now+120_000,"revoked_at":null});
    json!({
        "schema":"hepta.agentd.shared-artifact-owner.v1","agent_id":identity.agent_id.as_str(),
        "spawn_generation":identity.spawn_generation,"workspace":identity.workspace,
        "root":artifact_root,"storage_binding":digest("artifact.storage").to_string(),
        "trust":{"registry_id":"process.registry","withdrawal_scope_digest":scope.to_string(),
            "minimum_registry_generation":1,"genesis_predecessor_head_digest":Digest32::ZERO.to_string(),
            "minimum_authority_epoch":1,"writer_signers":[signer],"head_signers":[signer]},
        "writer_lease":{"lease_id":"process.lease","producer_id":"process.producer",
            "registry_id":"process.registry","withdrawal_scope_digest":scope.to_string(),
            "signer_id":"process.signer","signing_key_digest":key_digest.to_string(),
            "authority_epoch":1,"lease_generation":1,"issued_at":lease.issued_at,
            "expires_at":lease.expires_at,"signature":hex(&lease.signature)},
        "recovery":{"mode":"genesis"},"withdrawals":withdrawal_path,
        "withdrawal_receipt":{"binding":receipt.binding.to_string(),"scope_digest":scope.to_string(),
            "head_digest":receipt.head_digest.to_string(),"file_digest":receipt.file_digest.to_string(),
            "records":receipt.records,"encoded_bytes":receipt.encoded_bytes}
    })
}

fn load(
    root: &Path,
    value: &Value,
    identity: &AgentdIdentity,
) -> Result<LearningArtifactOwnerService, AgentdError> {
    let path = root.join("artifact-bootstrap.json");
    let bytes = serde_json::to_vec(value).expect("JSON");
    std::fs::write(&path, &bytes).expect("descriptor");
    load_shared_terminal_artifact_owner_v1(&path, Digest32::of_bytes(&bytes), identity)
}

fn publication(
    service: &LearningArtifactOwnerService,
    now: u64,
) -> LearningArtifactPublishRequestV1 {
    let manifest = LearningArtifactManifestV2 {
        artifact_id: id("process.model"),
        kind: ArtifactKind::Model,
        generation: Generation::new(1).expect("generation"),
        provenance_mode: ProvenanceModeV1::DatasetDerived,
        source_dataset_digests: vec![digest("fixture.dataset")],
        lineage_digests: vec![digest("fixture.lineage")],
        predecessor_ids: vec![],
        rollback_predecessor: None,
        bytes_digest: digest("fixture"),
        encoded_size_bytes: 7,
        training_code_digest: digest("fixture.code"),
        runtime_tuple_digest: digest("fixture.runtime"),
        device_profile_digest: digest("fixture.device"),
        objective_class_digest: digest("fixture.objective"),
        compatibility_digest: digest("fixture.compatibility"),
        schema_profile_digest: digest("fixture.schema"),
        normalization_digest: digest("fixture.normalization"),
        producer_id: id("process.producer"),
        created_at: now,
        expires_at: now + 30_000,
    };
    let predecessor = service.registry().snapshot().head_digest;
    let admission = admit_manifest_at_withdrawal_head_v3(
        service.withdrawal_registry(),
        service.withdrawal_registry().head_digest(),
        manifest.clone(),
        now,
    )
    .expect("manifest admission");
    let preview = ArtifactPublicationTransactionV1::begin(
        id("process.publish"),
        admission.clone(),
        service.withdrawal_registry(),
        service.registry(),
        predecessor,
        now,
    )
    .expect("preview");
    // Pure preview of the original compatibility registration. Only publish below
    // writes files and authenticates the exact signed CURRENT against the owner.
    let mut staged = service.registry().clone();
    staged
        .append(ArtifactEvent::Register {
            event_id: id(&format!(
                "artifact-publication:{}",
                preview.intent().intent_digest
            )),
            manifest: ArtifactManifest {
                artifact_id: manifest.artifact_id,
                kind: manifest.kind,
                generation: manifest.generation,
                predecessor_id: None,
                content_digest: manifest.bytes_digest,
                objective_digest: manifest.objective_class_digest,
                support_digest: admission.validated_manifest.manifest_digest,
                producer_id: manifest.producer_id,
                compatibility_digest: manifest.compatibility_digest,
                encoded_size_bytes: manifest.encoded_size_bytes,
            },
        })
        .expect("preview registration");
    let key = SigningKey::from_bytes(&[9; 32]);
    let mut current = SignedCurrentArtifactHeadV1 {
        withdrawal_scope_digest: service.withdrawal_registry().scope_digest().expect("scope"),
        binding: digest("artifact.storage"),
        witness: RegistryHeadWitnessV1 {
            registry_id: id("process.registry"),
            generation: Generation::new(1).expect("generation"),
            head_digest: staged.snapshot().head_digest,
            predecessor_head_digest: predecessor,
            authority_epoch: 1,
            signer_id: id("process.signer"),
            signing_key_digest: Digest32::of_bytes(&key.verifying_key().to_bytes()),
            issued_at: now,
            expires_at: now + 30_000,
        },
        signature: [0; 64],
    };
    current.signature = key.sign(&current.signing_bytes()).to_bytes();
    LearningArtifactPublishRequestV1 {
        operation_id: id("process.publish"),
        admission,
        payload: b"fixture".to_vec(),
        signed_current_head: current,
        expected_registry_predecessor_head: predecessor,
        now,
    }
}

fn resume(value: &mut Value, current: &SignedCurrentArtifactHeadV1) {
    let w = &current.witness;
    value["recovery"] = json!({"mode":"resume","current":{
        "withdrawal_scope_digest":current.withdrawal_scope_digest.to_string(),
        "binding":current.binding.to_string(),"signature":hex(&current.signature),
        "witness":{"registry_id":w.registry_id.to_string(),"generation":w.generation.get(),
            "head_digest":w.head_digest.to_string(),"predecessor_head_digest":w.predecessor_head_digest.to_string(),
            "authority_epoch":w.authority_epoch,"signer_id":w.signer_id.to_string(),
            "signing_key_digest":w.signing_key_digest.to_string(),
            "issued_at":w.issued_at,"expires_at":w.expires_at}
    }});
}

#[tokio::test]
async fn original_model_publication_cold_reopens_at_exact_signed_current() {
    let (root, identity) = release(Fixture::new(WitnessMode::Writable).await);
    let root_path = root.path().canonicalize().expect("root");
    let now = crate::authbus_ingress::now_ms().expect("native clock");
    let mut value = descriptor(&root_path, &identity, now);
    let mut service = load(&root_path, &value, &identity).expect("explicit genesis");
    let request = publication(
        &service,
        crate::authbus_ingress::now_ms().expect("publication clock"),
    );
    let receipt = service
        .publish(request.clone())
        .expect("original publication");
    resume(&mut value, &request.signed_current_head);
    assert!(
        load(&root_path, &value, &identity).is_err(),
        "one artifact writer"
    );
    drop(service);
    let recovered = load(&root_path, &value, &identity).expect("cold CURRENT recovery");
    assert_eq!(
        recovered
            .current_registry_view(crate::authbus_ingress::now_ms().expect("use clock"))
            .expect("verified CURRENT")
            .receipt()
            .head_digest,
        receipt.registry_head_digest
    );
    assert_eq!(
        recovered
            .registry()
            .manifest(&id("process.model"))
            .expect("exact model")
            .kind,
        ArtifactKind::Model
    );
    drop(recovered);
    value["recovery"]["current"]["signature"] = json!("00".repeat(64));
    assert!(load(&root_path, &value, &identity).is_err());
    value["recovery"] = json!({"mode":"genesis"});
    assert!(
        load(&root_path, &value, &identity).is_err(),
        "cannot reinterpret history as genesis"
    );
}

#[tokio::test]
async fn withdrawal_pin_and_missing_current_fail_before_owner_initialization() {
    let (root, identity) = release(Fixture::new(WitnessMode::Writable).await);
    let root_path = root.path().canonicalize().expect("root");
    let now = crate::authbus_ingress::now_ms().expect("clock");
    let value = descriptor(&root_path, &identity, now);
    for variant in 0..3 {
        let mut invalid = value.clone();
        match variant {
            0 => invalid["withdrawal_receipt"]["file_digest"] = json!(digest("wrong").to_string()),
            1 => invalid["recovery"] = json!({"mode":"resume"}),
            2 => invalid["spawn_generation"] = json!(identity.spawn_generation + 1),
            _ => unreachable!(),
        }
        assert!(load(&root_path, &invalid, &identity).is_err());
        assert_eq!(
            std::fs::read_dir(root_path.join("process-artifacts"))
                .expect("root")
                .count(),
            0
        );
    }
    assert!(load(&root_path, &value, &identity).is_ok());
}
