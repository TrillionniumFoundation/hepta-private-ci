use pretty_assertions::assert_eq;
use sqlx::Connection;
use tempfile::TempDir;

use super::EventRow;
use super::LocalLeaseOutboxError;
use super::OutboxRow;
use super::Sha256Digest;
use super::VerifiedEvents;
use super::outbox_digest;
use super::verify_event_outbox_pairing;
use super::verify_outbox_chain;
use super::verify_outbox_chain_with_payloads;
use crate::CognitiveStore;
use crate::LocalLeaseAcquire;
use crate::cognitive_test_support::agent_id;
use crate::cognitive_test_support::layout;

type TestResult<T = ()> = Result<T, Box<dyn std::error::Error>>;

fn checked_result(
    result: Result<Vec<OutboxRow>, LocalLeaseOutboxError>,
    events: &[EventRow],
) -> Result<String, String> {
    result
        .and_then(|rows| {
            verify_event_outbox_pairing(events, &rows)?;
            Ok(format!("{rows:?}"))
        })
        .map_err(|error| error.to_string())
}

#[tokio::test]
async fn verified_payload_reuse_preserves_outbox_and_pairing_errors() -> TestResult {
    for scenario in [
        "unchanged",
        "changed-payload",
        "changed-payload-with-valid-digests",
        "wrong-stored-digest",
        "malformed-stored-digest",
        "wrong-event-binding",
        "missing-event-binding",
    ] {
        let temp = TempDir::new()?;
        let owner = agent_id(213);
        let store = CognitiveStore::open(&layout(&temp, &owner)).await?;
        let lease_id = "lease:verified-payload";
        let handle = match store.acquire_local_lease(lease_id, 1, "fence:1").await? {
            LocalLeaseAcquire::Acquired(handle) | LocalLeaseAcquire::Replay(handle) => handle,
        };
        // Equal payload bytes on different admissions must never authorize an
        // event-ID substitution at the later pairing boundary.
        handle.admit("first", "topic", "shared payload").await?;
        handle.admit("second", "topic", "shared payload").await?;
        let mut connection = store.pool.acquire().await?;
        // These corruption fixtures are local to this temporary connection.
        sqlx::query("PRAGMA foreign_keys = OFF")
            .execute(&mut *connection)
            .await?;
        sqlx::query("PRAGMA ignore_check_constraints = ON")
            .execute(&mut *connection)
            .await?;
        let mut transaction = connection.begin().await?;
        let verified_events = VerifiedEvents::read(&mut transaction, lease_id, &owner).await?;
        let payloads = verified_events.payloads();
        let baseline = verify_outbox_chain(&mut transaction, lease_id, &owner).await?;
        let first = &baseline[0];
        let mut changed = baseline[1].clone();
        assert_eq!(
            payloads.matching_digest(&changed.event_id, &changed.payload_json),
            Some(Sha256Digest::for_bytes(changed.payload_json.as_bytes())),
        );
        assert_eq!(
            payloads.matching_digest(&changed.event_id, "changed payload"),
            None,
        );
        assert_eq!(
            payloads.matching_digest("absent-event", &changed.payload_json),
            None,
        );
        sqlx::query("DROP TRIGGER cognitive_local_outbox_no_update")
            .execute(&mut *transaction)
            .await?;
        let mut stored_payload_digest = changed.payload_sha256.as_str().to_owned();
        let mut recompute_row = false;
        match scenario {
            "unchanged" => {}
            "changed-payload" => changed.payload_json = "changed payload".to_owned(),
            "changed-payload-with-valid-digests" => {
                changed.payload_json = "changed payload".to_owned();
                changed.payload_sha256 = Sha256Digest::for_bytes(changed.payload_json.as_bytes());
                stored_payload_digest = changed.payload_sha256.as_str().to_owned();
                recompute_row = true;
            }
            "wrong-stored-digest" => stored_payload_digest = "0".repeat(64),
            "malformed-stored-digest" => stored_payload_digest = "invalid".to_owned(),
            "wrong-event-binding" => {
                changed.event_id = first.event_id.clone();
                recompute_row = true;
            }
            "missing-event-binding" => {
                changed.event_id = "absent-event".to_owned();
                recompute_row = true;
            }
            _ => unreachable!("enumerated corruption fixture"),
        }
        if recompute_row {
            changed.outbox_sha256 = outbox_digest(
                lease_id,
                changed.sequence,
                &changed.outbox_id,
                &changed.event_id,
                &changed.occurrence_key,
                &changed.owner_agent_id,
                changed.generation,
                &changed.fencing_token,
                &changed.topic,
                &changed.payload_sha256,
                &changed.previous_sha256,
            );
        }
        sqlx::query(
            "UPDATE cognitive_local_outbox
             SET event_id = ?, payload_json = ?, payload_sha256 = ?, outbox_sha256 = ?
             WHERE lease_id = ? AND outbox_sequence = ?",
        )
        .bind(&changed.event_id)
        .bind(&changed.payload_json)
        .bind(&stored_payload_digest)
        .bind(changed.outbox_sha256.as_str())
        .bind(lease_id)
        .bind(i64::try_from(changed.sequence)?)
        .execute(&mut *transaction)
        .await?;
        let original = checked_result(
            verify_outbox_chain(&mut transaction, lease_id, &owner).await,
            &verified_events.0,
        );
        let reused = checked_result(
            verify_outbox_chain_with_payloads(&mut transaction, lease_id, &owner, Some(&payloads))
                .await,
            &verified_events.0,
        );
        assert_eq!(reused, original, "{scenario}");
        assert_eq!(reused.is_ok(), scenario == "unchanged", "{scenario}");
        if scenario.ends_with("event-binding") || scenario == "changed-payload-with-valid-digests" {
            assert!(
                reused
                    .as_ref()
                    .is_err_and(|error| error.contains("not paired with the exact admitted event")),
                "{scenario}: {reused:?}",
            );
        }
        transaction.rollback().await?;
        drop(connection);
        drop(handle);
        store.close().await;
    }
    Ok(())
}

#[tokio::test]
async fn verified_payload_source_requires_complete_event_validation() -> TestResult {
    let temp = TempDir::new()?;
    let owner = agent_id(214);
    let store = CognitiveStore::open(&layout(&temp, &owner)).await?;
    let lease_id = "lease:verified-source";
    let handle = match store.acquire_local_lease(lease_id, 1, "fence:1").await? {
        LocalLeaseAcquire::Acquired(handle) | LocalLeaseAcquire::Replay(handle) => handle,
    };
    handle.admit("first", "topic", "original payload").await?;
    let mut transaction = store.pool.begin().await?;
    sqlx::query("DROP TRIGGER cognitive_local_events_no_update")
        .execute(&mut *transaction)
        .await?;
    sqlx::query("UPDATE cognitive_local_events SET payload_json = 'changed' WHERE lease_id = ?")
        .bind(lease_id)
        .execute(&mut *transaction)
        .await?;
    assert!(matches!(
        VerifiedEvents::read(&mut transaction, lease_id, &owner).await,
        Err(LocalLeaseOutboxError::Corrupt(message))
            if message.contains("event payload digest mismatch")
    ));
    transaction.rollback().await?;
    drop(handle);
    store.close().await;
    Ok(())
}
