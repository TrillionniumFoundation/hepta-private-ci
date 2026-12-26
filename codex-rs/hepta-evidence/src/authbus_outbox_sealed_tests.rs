use std::io::Write;
use std::os::unix::fs::OpenOptionsExt;
use std::os::unix::fs::PermissionsExt;

use codex_hepta_authbus::MessageIssuerRegistrySnapshot;
use codex_hepta_types::Digest32;
use ed25519_dalek::SigningKey;
use pretty_assertions::assert_eq;

use super::claim;
use super::config;
use super::enqueue;
use crate::AuthBusDeliveryState;
use crate::HeptaEvidenceStore;

#[tokio::test]
async fn revoked_sealed_snapshot_quarantines_without_mutating_issuer_metadata() {
    let temp = tempfile::tempdir().unwrap();
    let store = HeptaEvidenceStore::open(&config(temp.path()))
        .await
        .unwrap();
    let id = enqueue(&store, /*sequence*/ 1).await.delivery_id;
    let delivery = claim(&store, id, /*lease_ms*/ 60_000).await.unwrap();

    let registry_root = tempfile::tempdir().unwrap();
    std::fs::set_permissions(
        registry_root.path(),
        std::fs::Permissions::from_mode(/*mode*/ 0o700),
    )
    .unwrap();
    let parent = registry_root.path().canonicalize().unwrap();
    let path = parent.join("issuer.json");
    let key = SigningKey::from_bytes(&[37; 32]);
    let public_key_hex = key
        .verifying_key()
        .as_bytes()
        .iter()
        .map(|byte| format!("{byte:02x}"))
        .collect::<String>();
    let mut file = std::fs::OpenOptions::new()
        .create_new(true)
        .write(true)
        .mode(/*mode*/ 0o600)
        .open(&path)
        .unwrap();
    serde_json::to_writer(
        &mut file,
        &serde_json::json!({
            "schema_version": 1,
            "agent_id": "owner-queue",
            "issuer_id": "issuer:queue",
            "key_epoch": 1,
            "public_key_hex": public_key_hex,
            "revoked": true,
            "thread_ids": ["thread:queue"],
        }),
    )
    .unwrap();
    file.flush().unwrap();
    file.sync_all().unwrap();
    drop(file);
    let registry = MessageIssuerRegistrySnapshot::load(&path, &parent, "owner-queue").unwrap();
    let issuer = registry.issuer();
    assert!(issuer.is_revoked());
    assert!(
        store
            .ack_authbus_delivery(issuer, &delivery.lease, Digest32::of_bytes(b"ack"))
            .await
            .is_err()
    );
    assert_eq!(
        store.authbus_delivery_status(id).await.unwrap().state,
        AuthBusDeliveryState::Quarantined
    );
    let next = enqueue(&store, /*sequence*/ 2).await.delivery_id;
    assert_eq!(store.quarantine_authbus_issuer(issuer).await.unwrap(), 1);
    assert_eq!(
        store.authbus_delivery_status(next).await.unwrap().state,
        AuthBusDeliveryState::Quarantined
    );
}
