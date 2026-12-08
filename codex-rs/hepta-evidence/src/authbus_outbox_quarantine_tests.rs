use std::time::Duration;

use codex_hepta_authbus::Error;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use codex_state::SqliteConfig;
use codex_utils_absolute_path::AbsolutePathBuf;

use crate::authbus_test_support::TestAuthority;
use crate::*;

fn config(path: &std::path::Path) -> SqliteConfig {
    SqliteConfig::new_for_testing(AbsolutePathBuf::try_from(path.to_path_buf()).unwrap())
}

async fn enqueue(
    store: &HeptaEvidenceStore,
    authority: &TestAuthority,
    sequence: u64,
) -> AuthBusDeliveryStatus {
    let message = authority.message(
        format!("message:{sequence}"),
        StableId::new("subject:relay").unwrap(),
        Digest32::of_bytes(b"relay route"),
        Digest32::of_bytes(b"relay payload"),
        sequence,
        u64::MAX,
    );
    store
        .enqueue_authbus_message(
            &authority.host,
            &message,
            &message.claims.subject_id,
            message.claims.scope_digest,
            b"relay payload",
        )
        .await
        .unwrap()
}

async fn claim(
    store: &HeptaEvidenceStore,
    authority: &TestAuthority,
    delivery_id: Digest32,
    lease_ms: i64,
) -> Result<AuthBusDelivery, AuthBusOutboxError> {
    store
        .claim_authbus_delivery(
            &authority.host,
            AuthBusClaimRequest {
                delivery_id,
                subject_id: &StableId::new("subject:relay").unwrap(),
                scope_digest: Digest32::of_bytes(b"relay route"),
                worker_id: &StableId::new("worker:relay").unwrap(),
                lease_ms,
            },
        )
        .await
}

#[tokio::test]
async fn quarantine_requires_current_fence_and_survives_reopen_without_acknowledgement() {
    let temp = crate::authbus_test_support::private_tempdir().unwrap();
    let authority = TestAuthority::open(temp.path(), "issuer:relay", 1, 43).await;
    let sqlite = config(temp.path());
    let store = HeptaEvidenceStore::open(&sqlite).await.unwrap();
    let queued = enqueue(&store, &authority, /*sequence*/ 1).await;
    let other = enqueue(&store, &authority, /*sequence*/ 2).await;
    let delivery = claim(
        &store,
        &authority,
        queued.delivery_id,
        /*lease_ms*/ 60_000,
    )
    .await
    .unwrap();
    assert_eq!(delivery.attempts, 1);
    let renewed = store
        .renew_authbus_delivery(&authority.host, &delivery.lease, /*lease_ms*/ 60_000)
        .await
        .unwrap();
    let mut expected = store
        .authbus_delivery_status(queued.delivery_id)
        .await
        .unwrap();
    assert!(matches!(
        store
            .quarantine_authbus_delivery(&authority.host, &delivery.lease)
            .await,
        Err(AuthBusOutboxError::StaleLease)
    ));
    assert_eq!(
        store
            .authbus_delivery_status(queued.delivery_id)
            .await
            .unwrap(),
        expected
    );
    store
        .quarantine_authbus_delivery(&authority.host, &renewed)
        .await
        .unwrap();
    expected.state = AuthBusDeliveryState::Quarantined;
    expected.fence += 1;
    expected.lease_until_ms = None;
    store.pool.close().await;
    let reopened = HeptaEvidenceStore::open(&sqlite).await.unwrap();
    assert_eq!(
        reopened
            .authbus_delivery_status(queued.delivery_id)
            .await
            .unwrap(),
        expected
    );
    assert_eq!(
        reopened
            .authbus_delivery_status(other.delivery_id)
            .await
            .unwrap(),
        other
    );
    assert_eq!(
        enqueue(&reopened, &authority, /*sequence*/ 1).await,
        expected
    );
    assert!(matches!(
        claim(
            &reopened,
            &authority,
            queued.delivery_id,
            /*lease_ms*/ 60_000
        )
        .await,
        Err(AuthBusOutboxError::Unavailable)
    ));
    assert!(matches!(
        reopened
            .ack_authbus_delivery(&authority.host, &renewed, Digest32::of_bytes(b"late ack"))
            .await,
        Err(AuthBusOutboxError::Unavailable)
    ));
}

#[tokio::test]
async fn recovered_claim_reports_attempt_and_fences_expired_quarantine_worker() {
    let temp = crate::authbus_test_support::private_tempdir().unwrap();
    let authority = TestAuthority::open(temp.path(), "issuer:relay", 1, 43).await;
    let sqlite = config(temp.path());
    let store = HeptaEvidenceStore::open(&sqlite).await.unwrap();
    let queued = enqueue(&store, &authority, /*sequence*/ 1).await;
    let original = claim(&store, &authority, queued.delivery_id, /*lease_ms*/ 1)
        .await
        .unwrap();
    assert_eq!(original.attempts, 1);
    store.pool.close().await;
    tokio::time::sleep(Duration::from_millis(3)).await;
    let reopened = HeptaEvidenceStore::open(&sqlite).await.unwrap();
    assert!(matches!(
        reopened
            .quarantine_authbus_delivery(&authority.host, &original.lease)
            .await,
        Err(AuthBusOutboxError::StaleLease)
    ));
    let recovered = claim(
        &reopened,
        &authority,
        queued.delivery_id,
        /*lease_ms*/ 60_000,
    )
    .await
    .unwrap();
    assert_eq!(
        (recovered.lease.delivery_id(), recovered.attempts),
        (original.lease.delivery_id(), 2)
    );
    let mut expected = reopened
        .authbus_delivery_status(queued.delivery_id)
        .await
        .unwrap();
    assert!(matches!(
        reopened
            .quarantine_authbus_delivery(&authority.host, &original.lease)
            .await,
        Err(AuthBusOutboxError::StaleLease)
    ));
    assert_eq!(
        reopened
            .authbus_delivery_status(queued.delivery_id)
            .await
            .unwrap(),
        expected
    );
    reopened
        .quarantine_authbus_delivery(&authority.host, &recovered.lease)
        .await
        .unwrap();
    expected.state = AuthBusDeliveryState::Quarantined;
    expected.fence += 1;
    expected.lease_until_ms = None;
    assert_eq!(
        reopened
            .authbus_delivery_status(queued.delivery_id)
            .await
            .unwrap(),
        expected
    );
}

#[tokio::test]
async fn quarantine_rechecks_current_issuer_and_does_not_retire_other_messages() {
    let temp = crate::authbus_test_support::private_tempdir().unwrap();
    let authority = TestAuthority::open(temp.path(), "issuer:relay", 1, 43).await;
    let store = HeptaEvidenceStore::open(&config(temp.path()))
        .await
        .unwrap();
    let wrong_root = crate::authbus_test_support::private_tempdir().unwrap();
    let wrong_epoch = TestAuthority::open(wrong_root.path(), "issuer:relay", 2, 43).await;
    let queued = enqueue(&store, &authority, /*sequence*/ 1).await;
    let other = enqueue(&store, &authority, /*sequence*/ 2).await;
    let delivery = claim(
        &store,
        &authority,
        queued.delivery_id,
        /*lease_ms*/ 60_000,
    )
    .await
    .unwrap();
    let mut expected = store
        .authbus_delivery_status(queued.delivery_id)
        .await
        .unwrap();
    assert!(matches!(
        store
            .quarantine_authbus_delivery(&wrong_epoch.host, &delivery.lease)
            .await,
        Err(AuthBusOutboxError::Admission(
            AuthBusAdmissionError::Authentication(Error::IssuerMismatch)
        ))
    ));
    assert_eq!(
        store
            .authbus_delivery_status(queued.delivery_id)
            .await
            .unwrap(),
        expected
    );
    authority.revoke().await;
    assert!(matches!(
        store
            .quarantine_authbus_delivery(&authority.host, &delivery.lease)
            .await,
        Err(AuthBusOutboxError::Admission(
            AuthBusAdmissionError::Authentication(Error::Revoked)
        ))
    ));
    expected.state = AuthBusDeliveryState::Quarantined;
    expected.fence += 1;
    expected.lease_until_ms = None;
    assert_eq!(
        store
            .authbus_delivery_status(queued.delivery_id)
            .await
            .unwrap(),
        expected
    );
    assert_eq!(
        store
            .authbus_delivery_status(other.delivery_id)
            .await
            .unwrap(),
        other
    );
}
