use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use codex_state::SqliteConfig;
use codex_utils_absolute_path::AbsolutePathBuf;

use crate::authbus_test_support::TestAuthority;
use crate::*;

async fn enqueue(
    store: &HeptaEvidenceStore,
    authority: &TestAuthority,
    sequence: u64,
) -> AuthBusDeliveryStatus {
    let message = authority.message(
        format!("message:{sequence}"),
        StableId::new("subject:rotating-issuer").unwrap(),
        Digest32::of_bytes(b"rotation route"),
        Digest32::of_bytes(b"rotation payload"),
        sequence,
        u64::MAX,
    );
    store
        .enqueue_authbus_message(
            &authority.host,
            &message,
            &message.claims.subject_id,
            message.claims.scope_digest,
            b"rotation payload",
        )
        .await
        .unwrap()
}

#[tokio::test]
async fn current_issuer_scan_cannot_be_starved_by_older_epochs_or_other_issuers() {
    let temp = crate::authbus_test_support::private_tempdir().unwrap();
    let config = SqliteConfig::new_for_testing(
        AbsolutePathBuf::try_from(temp.path().to_path_buf()).unwrap(),
    );
    let store = HeptaEvidenceStore::open(&config).await.unwrap();
    let old = TestAuthority::open(temp.path(), "issuer:rotation", 1, 49).await;
    let foreign = TestAuthority::open(temp.path(), "issuer:other", 2, 49).await;
    let current_root = crate::authbus_test_support::private_tempdir().unwrap();
    let current = TestAuthority::open(current_root.path(), "issuer:rotation", 2, 49).await;
    let mut previous = Vec::new();
    for sequence in 1..=17 {
        previous.push(enqueue(&store, &old, sequence).await);
    }
    let mut foreign_status = enqueue(&store, &foreign, /*sequence*/ 1).await;
    // Make every pre-existing message sort before the new epoch, independent
    // of clock resolution or random envelope-digest ordering.
    sqlx::query("UPDATE authbus_outbox SET available_at_ms = 0, fence = fence + 1")
        .execute(&store.pool)
        .await
        .unwrap();
    for status in previous
        .iter_mut()
        .chain(std::iter::once(&mut foreign_status))
    {
        status.available_at_ms = 0;
        status.fence += 1;
    }
    let current_status = enqueue(&store, &current, /*sequence*/ 1).await;
    let subject = &current_status.subject_id;
    let scope = current_status.scope_digest;
    let unfiltered = store
        .pending_authbus_deliveries(subject, scope, /*limit*/ 16)
        .await
        .unwrap();
    assert_eq!(unfiltered.len(), 16);
    assert!(
        unfiltered
            .iter()
            .all(|row| row.delivery_id != current_status.delivery_id)
    );
    assert_eq!(
        store
            .pending_authbus_deliveries_for_issuer(
                subject,
                scope,
                &current.handle().await,
                /*limit*/ 1
            )
            .await
            .unwrap(),
        vec![current_status.clone()]
    );
    assert_eq!(
        store
            .pending_authbus_deliveries_for_issuer(
                subject,
                scope,
                &foreign.handle().await,
                /*limit*/ 1
            )
            .await
            .unwrap(),
        vec![foreign_status]
    );
    // Selecting a newly installed epoch does not imply revoking the old one.
    let mut retained = store
        .pending_authbus_deliveries_for_issuer(
            subject,
            scope,
            &old.handle().await,
            /*limit*/ 128,
        )
        .await
        .unwrap();
    previous.sort_by_key(|row| row.delivery_id.to_string());
    retained.sort_by_key(|row| row.delivery_id.to_string());
    assert_eq!(retained, previous);
}
