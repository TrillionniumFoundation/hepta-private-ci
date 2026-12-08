use codex_hepta_authbus::Error;
use codex_hepta_types::StableId;
use codex_state::SqliteConfig;
use codex_utils_absolute_path::AbsolutePathBuf;
use tempfile::TempDir;

use super::*;
use crate::authbus_test_support::TestAuthority;

fn fixture(authority: &TestAuthority, sequence: u64) -> SignedMessage {
    authority.message(
        format!("message:{sequence}"),
        StableId::new("subject:durable").unwrap(),
        Digest32::of_bytes(b"scope"),
        Digest32::of_bytes(b"payload"),
        sequence,
        u64::MAX,
    )
}

fn config(temp: &TempDir) -> SqliteConfig {
    SqliteConfig::new_for_testing(AbsolutePathBuf::try_from(temp.path().to_path_buf()).unwrap())
}

async fn admit(
    store: &HeptaEvidenceStore,
    authority: &TestAuthority,
    sequence: u64,
) -> Result<VerificationReceipt, AuthBusAdmissionError> {
    let message = fixture(authority, sequence);
    store
        .admit_authbus_message(
            &authority.host,
            &message,
            &message.claims.subject_id,
            message.claims.scope_digest,
            message.claims.payload_digest,
        )
        .await
}

#[tokio::test]
async fn replay_fence_survives_reopen_and_preserves_full_unsigned_sequence() {
    let temp = crate::authbus_test_support::private_tempdir().unwrap();
    let authority = TestAuthority::open(temp.path(), "issuer:durable", 1, 19).await;
    let sqlite = config(&temp);
    let store = HeptaEvidenceStore::open(&sqlite).await.unwrap();
    admit(&store, &authority, u64::MAX - 1).await.unwrap();
    store.pool.close().await;
    let reopened = HeptaEvidenceStore::open(&sqlite).await.unwrap();
    assert!(matches!(
        admit(&reopened, &authority, u64::MAX - 1).await,
        Err(AuthBusAdmissionError::Authentication(Error::Replay))
    ));
    let receipt = admit(&reopened, &authority, u64::MAX).await.unwrap();
    assert_eq!(receipt.sequence, u64::MAX);
    assert!(matches!(
        admit(&reopened, &authority, 1).await,
        Err(AuthBusAdmissionError::Authentication(Error::Replay))
    ));
}

#[tokio::test]
async fn independent_database_handles_cannot_both_admit_one_sequence() {
    let temp = crate::authbus_test_support::private_tempdir().unwrap();
    let authority = TestAuthority::open(temp.path(), "issuer:durable", 1, 19).await;
    let sqlite = config(&temp);
    let first = HeptaEvidenceStore::open(&sqlite).await.unwrap();
    let second = HeptaEvidenceStore::open(&sqlite).await.unwrap();
    let (left, right) = tokio::join!(admit(&first, &authority, 1), admit(&second, &authority, 1));
    assert_eq!(usize::from(left.is_ok()) + usize::from(right.is_ok()), 1);
    let rejected = left.err().or_else(|| right.err()).unwrap();
    assert!(matches!(
        rejected,
        AuthBusAdmissionError::Authentication(Error::Replay)
    ));
}

#[tokio::test]
async fn rejected_authentication_does_not_consume_sequence() {
    let temp = crate::authbus_test_support::private_tempdir().unwrap();
    let authority = TestAuthority::open(temp.path(), "issuer:durable", 1, 19).await;
    let store = HeptaEvidenceStore::open(&config(&temp)).await.unwrap();
    let mut message = fixture(&authority, 1);
    message.signature[0] ^= 1;
    let result = store
        .admit_authbus_message(
            &authority.host,
            &message,
            &message.claims.subject_id,
            message.claims.scope_digest,
            message.claims.payload_digest,
        )
        .await;
    assert!(matches!(
        result,
        Err(AuthBusAdmissionError::Authentication(
            Error::InvalidSignature
        ))
    ));
    admit(&store, &authority, 1).await.unwrap();
}

#[tokio::test]
async fn capacity_failure_does_not_burn_a_new_replay_key() {
    let temp = crate::authbus_test_support::private_tempdir().unwrap();
    let authority = TestAuthority::open(temp.path(), "issuer:durable", 1, 19).await;
    let store = HeptaEvidenceStore::open(&config(&temp)).await.unwrap();
    sqlx::query(
        "WITH RECURSIVE n(x) AS (SELECT 1 UNION ALL SELECT x+1 FROM n WHERE x < 16384)
        INSERT INTO authbus_replay_sequences SELECT 'fixture:' || x, zeroblob(8),
        'fixture', zeroblob(32), zeroblob(8), zeroblob(32) FROM n",
    )
    .execute(&store.pool)
    .await
    .unwrap();
    assert!(matches!(
        admit(&store, &authority, 1).await,
        Err(AuthBusAdmissionError::Authentication(
            Error::CapacityExceeded
        ))
    ));
    sqlx::query("DELETE FROM authbus_replay_sequences WHERE issuer_id = 'fixture:1'")
        .execute(&store.pool)
        .await
        .unwrap();
    admit(&store, &authority, 1).await.unwrap();
}
