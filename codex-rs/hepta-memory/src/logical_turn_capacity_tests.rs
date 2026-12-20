use pretty_assertions::assert_eq;
use tempfile::TempDir;

use super::MAX_REGISTRY_ROWS;
use super::append_attempt;
use super::attempt_from_existing_for_supersede;
use super::ensure_identity;
use super::ensure_requested_lease;
use super::genesis_attempt_digest;
use super::logical_identity_digest;
use super::now_unix_i64;
use super::now_unix_seconds;
use crate::CognitiveStore;
use crate::LocalLeaseBinding;
use crate::LocalLeaseOutboxError;
use crate::LocalLeaseState;
use crate::LogicalTurnAttempt;
use crate::LogicalTurnAttemptRequest;
use crate::LogicalTurnAttemptTransition;
use crate::LogicalTurnInspectionDisposition;
use crate::LogicalTurnRegistryError;
use crate::LogicalTurnRequest;
use crate::cognitive_test_support::agent_id;
use crate::cognitive_test_support::layout;
use crate::local_lease_outbox::append_lease;
use crate::local_lease_outbox::load_lease_chain;
use codex_hepta_contracts::Sha256Digest;

const TABLE_COUNTS_QUERY: &str = "SELECT
    (SELECT COUNT(*) FROM cognitive_logical_turns),
    (SELECT COUNT(*) FROM cognitive_logical_turn_attempts),
    (SELECT COUNT(*) FROM cognitive_local_leases)";

fn physical_attempt(number: u64, expiry: u64) -> LogicalTurnAttemptRequest {
    LogicalTurnAttemptRequest::new(
        format!("attempt:capacity:{number}"),
        format!("lease:capacity:{number}"),
        format!("journal:capacity:{number}"),
        format!("trajectory:capacity:{number}"),
        format!("occurrence:capacity:{number}"),
        /*authority_epoch*/ 1,
        /*owner_epoch*/ 1,
        /*generation*/ 1,
        format!("fence:capacity:{number}"),
        expiry,
    )
    .expect("valid physical attempt")
}

async fn seed_reader_valid_history(
    store: &CognitiveStore,
    request: &LogicalTurnRequest,
) -> LogicalTurnAttempt {
    let mut transaction = store
        .pool
        .begin_with("BEGIN IMMEDIATE")
        .await
        .expect("begin seed");
    let identity = logical_identity_digest(
        store.owner_agent_id(),
        &request.logical_turn_id,
        &request.scope_key,
        &request.logical_binding_sha256,
    );
    ensure_identity(&mut transaction, store.owner_agent_id(), request, &identity)
        .await
        .expect("ordinary logical identity codec");
    let mut head: Option<LogicalTurnAttempt> = None;
    // Seed a bounded structural history with the real append codecs. This is
    // not a simulation of elapsed clocks or thousands of public takeovers.
    // The final public operation must validate the entire stored chain.
    for number in 1..=MAX_REGISTRY_ROWS / 2 {
        let number = u64::try_from(number).expect("bounded attempt number");
        let physical = physical_attempt(number, /*expiry*/ 1);
        ensure_requested_lease(&mut transaction, store, &physical)
            .await
            .expect("fresh physical lease");
        let previous_sha256 = if let Some(previous) = head.as_ref() {
            let superseded = append_attempt(
                &mut transaction,
                store.owner_agent_id(),
                request,
                &attempt_from_existing_for_supersede(previous),
                previous.registry_sequence + 1,
                previous.attempt_no,
                LogicalTurnAttemptTransition::Superseded,
                Some(&physical.attempt_id),
                &previous.attempt_sha256,
                now_unix_i64().expect("recorded timestamp"),
            )
            .await
            .expect("superseded historical witness");
            let (old_head, _) =
                load_lease_chain(&mut transaction, &previous.lease_id, store.owner_agent_id())
                    .await
                    .expect("old physical history");
            let old_head = old_head.expect("old active lease");
            let binding = LocalLeaseBinding::new(
                previous.authority_epoch,
                previous.owner_epoch,
                previous.lease_expires_at_unix_seconds,
            )
            .expect("same historical binding");
            append_lease(
                &mut transaction,
                &previous.lease_id,
                store.owner_agent_id(),
                previous.generation,
                &previous.fencing_token,
                LocalLeaseState::RolledBack,
                Some(&old_head),
                Some(&binding),
            )
            .await
            .expect("retire old physical lease");
            superseded.attempt_sha256
        } else {
            genesis_attempt_digest()
        };
        head = Some(
            append_attempt(
                &mut transaction,
                store.owner_agent_id(),
                request,
                &physical,
                2 * number - 1,
                number,
                LogicalTurnAttemptTransition::Active,
                /*superseded_by_attempt_id*/ None,
                &previous_sha256,
                now_unix_i64().expect("recorded timestamp"),
            )
            .await
            .expect("active historical winner"),
        );
    }
    transaction.commit().await.expect("commit seeded history");
    head.expect("final active attempt")
}

#[tokio::test]
async fn full_registry_refuses_two_row_takeover_but_keeps_physical_terminal_path() {
    let temp = TempDir::new().expect("temporary store");
    let owner_number = 203;
    let owner = agent_id(owner_number);
    let store_layout = layout(&temp, &owner);
    let store = CognitiveStore::open(&store_layout)
        .await
        .expect("open store");
    let request = LogicalTurnRequest::new(
        "logical-turn:capacity",
        "scope:capacity",
        Sha256Digest::for_bytes(b"logical-capacity"),
    )
    .expect("logical request");
    let head = seed_reader_valid_history(&store, &request).await;
    let before = store
        .inspect_logical_turn(request.clone())
        .await
        .expect("verify full history");
    assert_eq!(before.head, Some(head.clone()));
    assert_eq!(
        before.disposition,
        LogicalTurnInspectionDisposition::ExpiredZeroEvidence
    );
    assert_eq!(
        head.registry_sequence,
        u64::try_from(MAX_REGISTRY_ROWS - 1).expect("bounded head")
    );
    assert!(before.evidence.is_empty());
    let old_lease = before.lease_head.clone().expect("exact active lease");

    let counts: (i64, i64, i64) = sqlx::query_as(TABLE_COUNTS_QUERY)
        .fetch_one(&store.pool)
        .await
        .expect("counts before refusal");
    let fresh_number = u64::try_from(MAX_REGISTRY_ROWS).expect("bounded fresh identity");
    let expiry = now_unix_seconds().expect("clock") + 3_600;
    let fresh = physical_attempt(fresh_number, expiry);
    let result = store
        .reserve_or_replay_logical_turn(request.clone(), fresh.clone())
        .await;
    assert!(matches!(
        result,
        Err(LogicalTurnRegistryError::Lease(
            LocalLeaseOutboxError::CapacityExceeded {
                resource: "logical-turn registry",
                maximum: MAX_REGISTRY_ROWS,
            }
        ))
    ));
    let after_counts: (i64, i64, i64) = sqlx::query_as(TABLE_COUNTS_QUERY)
        .fetch_one(&store.pool)
        .await
        .expect("counts after refusal");
    assert_eq!(after_counts, counts);
    assert_eq!(
        store
            .inspect_local_lease_head(&fresh.lease_id)
            .await
            .expect("fresh lease still absent")
            .head,
        None,
    );
    assert_eq!(
        store
            .inspect_local_lease_head(&head.lease_id)
            .await
            .expect("old lease untouched")
            .head,
        Some(old_lease.clone()),
    );

    // Full logical history does not consume the physical lease's own terminal
    // slot or change the original explicit timeout identity/expiry rules.
    let lease = store
        .reopen_host_bound_lease(
            old_lease,
            head.authority_epoch,
            head.owner_epoch,
            head.lease_expires_at_unix_seconds,
        )
        .await
        .expect("exact bound timeout handle");
    let terminal = lease
        .expire_lease()
        .await
        .expect("explicit expired lease terminalization");
    assert_eq!(terminal.state, LocalLeaseState::RolledBack);
    drop(lease);
    store.close().await;
    let reopened = CognitiveStore::open(&store_layout)
        .await
        .expect("reopen bounded store");
    let after = reopened
        .inspect_logical_turn(request)
        .await
        .expect("read complete retained history");
    let mut expected = before;
    expected.lease_head = Some(terminal);
    expected.disposition = LogicalTurnInspectionDisposition::TerminalPhysicalLease;
    expected.observed_at_unix_seconds = after.observed_at_unix_seconds;
    assert_eq!(after, expected);
    reopened.close().await;
}
