//! Independent test selector and native bootstrap codec. These fixture records
//! are trusted test input; neither production sidecar nor journal grants it.
use super::*;
use codex_hepta_agentd::RidgeReadoutBindingV1;
use codex_hepta_agentd::RidgeReadoutReceiptV1;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;

pub(super) fn selector_key() -> [u8; 32] {
    SigningKey::from_bytes(&[211; 32])
        .verifying_key()
        .to_bytes()
}
pub(super) fn selector(trust: &ArtifactOwnerTrustV1, key: [u8; 32]) -> ArtifactSelectionVerifierV1 {
    ArtifactSelectionVerifierV1::new(
        ArtifactSelectionTrustV1 {
            registry_id: trust.registry_id.clone(),
            withdrawal_scope_digest: trust.withdrawal_scope_digest,
            minimum_authority_epoch: 1,
            selectors: vec![TrustedArtifactSelectorV1 {
                selector_id: id("native-readout-selector"),
                verifying_key: key,
                minimum_authority_epoch: 1,
                maximum_authority_epoch: 1,
                valid_from: 1,
                expires_at: 1_000,
                revoked_at: None,
            }],
        },
        trust,
    )
    .unwrap()
}
pub(super) fn selection(
    r: &Ready,
    publish: &LearningArtifactPublishRequestV1,
) -> SignedArtifactSelectionV1 {
    let current = r.owner.current_registry_view(50).unwrap();
    let m = current.registry().manifest(&publish.operation_id).unwrap();
    let mut signed = SignedArtifactSelectionV1 {
        selection_id: id("native-readout-selection"),
        artifact_id: m.artifact_id.clone(),
        registry_id: r.publication.config.trust.registry_id.clone(),
        withdrawal_scope_digest: r.publication.config.trust.withdrawal_scope_digest,
        registry_head_digest: current.receipt().head_digest,
        current_witness_digest: current.witness_digest(),
        current_trust_digest: current.trust_digest(),
        artifact_kind: m.kind,
        artifact_generation: m.generation,
        predecessor_id: m.predecessor_id.clone(),
        content_digest: m.content_digest,
        objective_digest: m.objective_digest,
        support_digest: m.support_digest,
        compatibility_digest: m.compatibility_digest,
        encoded_size_bytes: m.encoded_size_bytes,
        selector_id: id("native-readout-selector"),
        selector_credential_digest: digest("native-readout-selector-credential"),
        signing_key_digest: Digest32::of_bytes(&selector_key()),
        authority_epoch: 1,
        issued_at: 50,
        expires_at: 200,
        signature: [0; 64],
    };
    signed.signature = SigningKey::from_bytes(&[211; 32])
        .sign(&signed.signing_bytes())
        .to_bytes();
    signed
}

pub(super) fn identity(v: &RidgeReadoutRegistrationIdentityV1) -> serde_json::Value {
    let b = &v.original_binding;
    serde_json::json!({
        "namespace":v.namespace_digest.to_string(), "file_pair":v.file_pair_digest.to_string(),
        "ledger":v.ledger_identity_digest.to_string(), "selector":v.selector_trust_digest.to_string(),
        "artifact_trust":v.artifact_trust_digest.to_string(), "artifact_store":v.artifact_storage_binding.to_string(),
        "binding": {
            "slot_id":b.slot_id.as_str(), "cell_id":b.cell_id.as_str(), "artifact_id":b.artifact_id.as_str(),
            "manifest_digest":b.manifest_digest.to_string(), "payload_digest":b.payload_digest.to_string(),
            "head_digest":b.head_digest.to_string(), "exact_parent_digest":b.exact_parent_digest.to_string(),
            "memory_owner_domain":b.memory_owner_domain.to_string(),
            "original_objective_digest":b.original_objective_digest.to_string(),
            "running_g2_source_frontier":b.running_g2_source_frontier.to_string(),
            "feature_width":b.feature_width, "action_width":b.action_width,
        },
    })
}
pub(super) fn restore_identity(v: &serde_json::Value) -> RidgeReadoutRegistrationIdentityV1 {
    fn d(v: &serde_json::Value, field: &str) -> Digest32 {
        v[field].as_str().unwrap().parse().unwrap()
    }
    let b = &v["binding"];
    RidgeReadoutRegistrationIdentityV1 {
        namespace_digest: d(v, "namespace"),
        file_pair_digest: d(v, "file_pair"),
        ledger_identity_digest: d(v, "ledger"),
        selector_trust_digest: d(v, "selector"),
        artifact_trust_digest: d(v, "artifact_trust"),
        artifact_storage_binding: d(v, "artifact_store"),
        original_binding: RidgeReadoutBindingV1 {
            slot_id: id(b["slot_id"].as_str().unwrap()),
            cell_id: id(b["cell_id"].as_str().unwrap()),
            artifact_id: id(b["artifact_id"].as_str().unwrap()),
            manifest_digest: d(b, "manifest_digest"),
            payload_digest: d(b, "payload_digest"),
            head_digest: d(b, "head_digest"),
            exact_parent_digest: d(b, "exact_parent_digest"),
            memory_owner_domain: d(b, "memory_owner_domain"),
            original_objective_digest: d(b, "original_objective_digest"),
            running_g2_source_frontier: d(b, "running_g2_source_frontier"),
            feature_width: b["feature_width"].as_u64().unwrap().try_into().unwrap(),
            action_width: b["action_width"].as_u64().unwrap().try_into().unwrap(),
        },
    }
}
pub(super) fn receipt(v: &RidgeReadoutReceiptV1) -> serde_json::Value {
    serde_json::json!({"sequence":v.sequence, "checkpoint":v.checkpoint_digest.to_string(),
        "epoch":v.epoch, "operation":v.operation_id.as_ref().map(StableId::as_str),
        "kind":format!("{:?}",v.kind)})
}
pub(super) fn handles(root: &Path) -> RidgeReadoutFilesV1 {
    RidgeReadoutFilesV1 {
        journal: OpenOptions::new()
            .read(true)
            .write(true)
            .open(root.join("journal"))
            .unwrap(),
        witness: OpenOptions::new()
            .read(true)
            .write(true)
            .open(root.join("witness"))
            .unwrap(),
        record_capacity: 64,
    }
}
