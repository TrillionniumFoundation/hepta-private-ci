use pretty_assertions::assert_eq;
use tempfile::TempDir;

use super::MAX_REGISTRY_ROWS;
use super::attempt_digest;
use super::attempt_from_existing_for_supersede;
use super::digest_parts;
use super::ensure_identity;
use super::genesis_attempt_digest;
use super::logical_identity_digest;
use super::now_unix_i64;
use super::now_unix_seconds;
use crate::CognitiveStore;
use crate::LocalLease;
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

fn fixture_i64(value: u64) -> i64 {
    i64::try_from(value).expect("bounded fixture integer")
}

fn fixture_lease_state(state: LocalLeaseState) -> &'static str {
    match state {
        LocalLeaseState::Active => "active",
        LocalLeaseState::Released => "released",
        LocalLeaseState::RolledBack => "rolled_back",
    }
}

// Use the same domain and framed fields as the original bound-lease codec.
// The public inspection below independently verifies every stored lease row.
fn fixture_bound_lease(
    store: &CognitiveStore,
    physical: &LogicalTurnAttemptRequest,
    previous: Option<&LocalLease>,
) -> LocalLease {
    let binding = LocalLeaseBinding::new(
        physical.authority_epoch,
        physical.owner_epoch,
        physical.lease_expires_at_unix_seconds,
    )
    .expect("valid fixture binding");
    let state = if previous.is_some() {
        LocalLeaseState::RolledBack
    } else {
        LocalLeaseState::Active
    };
    let sequence = previous.map_or(/*default*/ 1, |row| row.lease_sequence + 1);
    let previous_sha256 = previous
        .map(|row| row.lease_sha256.clone())
        .unwrap_or_else(|| Sha256Digest::for_bytes(b"hepta-memory:local-lease:genesis:v1"));
    let lease_sha256 = digest_parts(
        b"hepta-memory:local-lease:v2",
        &[
            physical.lease_id.as_bytes(),
            &sequence.to_be_bytes(),
            store.owner_agent_id().as_str().as_bytes(),
            &physical.generation.to_be_bytes(),
            physical.fencing_token.as_bytes(),
            fixture_lease_state(state).as_bytes(),
            &binding.authority_epoch.to_be_bytes(),
            &binding.owner_epoch.to_be_bytes(),
            &binding.lease_expires_at_unix_seconds.to_be_bytes(),
            previous_sha256.as_str().as_bytes(),
        ],
    );
    LocalLease {
        lease_id: physical.lease_id.clone(),
        lease_sequence: sequence,
        owner_agent_id: store.owner_agent_id().clone(),
        generation: physical.generation,
        fencing_token: physical.fencing_token.clone(),
        state,
        authority_epoch: Some(binding.authority_epoch),
        owner_epoch: Some(binding.owner_epoch),
        lease_expires_at_unix_seconds: Some(binding.lease_expires_at_unix_seconds),
        previous_sha256,
        lease_sha256,
    }
}

fn fixture_attempt(
    request: &LogicalTurnRequest,
    physical: &LogicalTurnAttemptRequest,
    active_lease: &LocalLease,
    previous: Option<&LogicalTurnAttempt>,
    superseded_by_attempt_id: Option<&str>,
    recorded_at_unix_seconds: i64,
) -> LogicalTurnAttempt {
    let transition = if superseded_by_attempt_id.is_some() {
        LogicalTurnAttemptTransition::Superseded
    } else {
        LogicalTurnAttemptTransition::Active
    };
    let registry_sequence = previous.map_or(/*default*/ 1, |row| row.registry_sequence + 1);
    let attempt_no = match (previous, transition) {
        (Some(row), LogicalTurnAttemptTransition::Superseded) => row.attempt_no,
        (Some(row), LogicalTurnAttemptTransition::Active) => row.attempt_no + 1,
        (None, _) => 1,
    };
    let previous_sha256 = previous
        .map(|row| row.attempt_sha256.clone())
        .unwrap_or_else(genesis_attempt_digest);
    let attempt_sha256 = attempt_digest(
        &active_lease.owner_agent_id,
        request,
        physical,
        registry_sequence,
        attempt_no,
        transition,
        superseded_by_attempt_id,
        &active_lease.lease_sha256,
        &previous_sha256,
    );
    LogicalTurnAttempt {
        owner_agent_id: active_lease.owner_agent_id.clone(),
        logical_turn_id: request.logical_turn_id.clone(),
        registry_sequence,
        attempt_no,
        attempt_id: physical.attempt_id.clone(),
        transition,
        superseded_by_attempt_id: superseded_by_attempt_id.map(str::to_string),
        logical_binding_sha256: request.logical_binding_sha256.clone(),
        lease_id: physical.lease_id.clone(),
        lease_sequence: active_lease.lease_sequence,
        lease_head_sha256: active_lease.lease_sha256.clone(),
        journal_id: physical.journal_id.clone(),
        trajectory_id: physical.trajectory_id.clone(),
        occurrence_key: physical.occurrence_key.clone(),
        generation: physical.generation,
        authority_epoch: physical.authority_epoch,
        owner_epoch: physical.owner_epoch,
        fencing_token: physical.fencing_token.clone(),
        lease_expires_at_unix_seconds: physical.lease_expires_at_unix_seconds,
        previous_sha256,
        attempt_sha256,
        recorded_at_unix_seconds,
    }
}

async fn insert_fixture_rows(
    transaction: &mut sqlx::Transaction<'_, sqlx::Sqlite>,
    leases: &[LocalLease],
    attempts: &[LogicalTurnAttempt],
    recorded_at_unix_seconds: i64,
) {
    // At most 704 parameters per statement, including the 22-column rows.
    // Only fixed SQL punctuation is formatted; every fixture value is bound.
    const BATCH_ROWS: usize = 32;
    for chunk in leases.chunks(BATCH_ROWS) {
        let placeholders = vec!["(?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)"; chunk.len()].join(", ");
        let mut query = sqlx::query(sqlx::AssertSqlSafe(format!(
            "INSERT INTO cognitive_local_leases (
                lease_id, lease_sequence, owner_agent_id, generation, fencing_token,
                state, authority_epoch, owner_epoch, lease_expires_at_unix_seconds,
                previous_sha256, lease_sha256, recorded_at_unix_seconds
             ) VALUES {placeholders}"
        )));
        for row in chunk {
            query = query
                .bind(&row.lease_id)
                .bind(fixture_i64(row.lease_sequence))
                .bind(row.owner_agent_id.as_str())
                .bind(fixture_i64(row.generation))
                .bind(&row.fencing_token)
                .bind(fixture_lease_state(row.state))
                .bind(row.authority_epoch.map(fixture_i64))
                .bind(row.owner_epoch.map(fixture_i64))
                .bind(row.lease_expires_at_unix_seconds.map(fixture_i64))
                .bind(row.previous_sha256.as_str())
                .bind(row.lease_sha256.as_str())
                .bind(recorded_at_unix_seconds);
        }
        query
            .execute(&mut **transaction)
            .await
            .expect("insert bounded lease fixture batch");
    }
    for chunk in attempts.chunks(BATCH_ROWS) {
        let placeholders =
            vec!["(?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)"; chunk.len()]
                .join(", ");
        let mut query = sqlx::query(sqlx::AssertSqlSafe(format!(
            "INSERT INTO cognitive_logical_turn_attempts (
                owner_agent_id, logical_turn_id, registry_sequence, attempt_no,
                attempt_id, transition, superseded_by_attempt_id,
                logical_binding_sha256, lease_id, lease_sequence, lease_head_sha256,
                journal_id, trajectory_id, occurrence_key, generation,
                authority_epoch, owner_epoch, fencing_token,
                lease_expires_at_unix_seconds, previous_sha256, attempt_sha256,
                recorded_at_unix_seconds
             ) VALUES {placeholders}"
        )));
        for row in chunk {
            query = query
                .bind(row.owner_agent_id.as_str())
                .bind(&row.logical_turn_id)
                .bind(fixture_i64(row.registry_sequence))
                .bind(fixture_i64(row.attempt_no))
                .bind(&row.attempt_id)
                .bind(row.transition.as_str())
                .bind(row.superseded_by_attempt_id.as_deref())
                .bind(row.logical_binding_sha256.as_str())
                .bind(&row.lease_id)
                .bind(fixture_i64(row.lease_sequence))
                .bind(row.lease_head_sha256.as_str())
                .bind(&row.journal_id)
                .bind(&row.trajectory_id)
                .bind(&row.occurrence_key)
                .bind(fixture_i64(row.generation))
                .bind(fixture_i64(row.authority_epoch))
                .bind(fixture_i64(row.owner_epoch))
                .bind(&row.fencing_token)
                .bind(fixture_i64(row.lease_expires_at_unix_seconds))
                .bind(row.previous_sha256.as_str())
                .bind(row.attempt_sha256.as_str())
                .bind(row.recorded_at_unix_seconds);
        }
        query
            .execute(&mut **transaction)
            .await
            .expect("insert bounded registry fixture batch");
    }
}

async fn seed_reader_valid_history(
    store: &CognitiveStore,
    request: &LogicalTurnRequest,
) -> LogicalTurnAttempt {
    let recorded_at = now_unix_i64().expect("recorded timestamp");
    let mut leases: Vec<LocalLease> = Vec::with_capacity(MAX_REGISTRY_ROWS - 1);
    let mut attempts: Vec<LogicalTurnAttempt> = Vec::with_capacity(MAX_REGISTRY_ROWS - 1);
    // Build the same 8192 physical attempts and 16383-row logical history
    // without a SQL round trip for every fixture lookup and every row.
    // The public inspection below still verifies the complete stored chains.
    for number in 1..=MAX_REGISTRY_ROWS / 2 {
        let number = u64::try_from(number).expect("bounded attempt number");
        let physical = physical_attempt(number, /*expiry*/ 1);
        if let Some(previous) = attempts.last() {
            let old_physical = attempt_from_existing_for_supersede(previous);
            let old_active = leases.last().expect("previous active fixture lease");
            let superseded = fixture_attempt(
                request,
                &old_physical,
                old_active,
                Some(previous),
                Some(&physical.attempt_id),
                recorded_at,
            );
            let terminal = fixture_bound_lease(store, &old_physical, Some(old_active));
            attempts.push(superseded);
            leases.push(terminal);
        }
        let active = fixture_bound_lease(store, &physical, /*previous*/ None);
        let next = fixture_attempt(
            request,
            &physical,
            &active,
            attempts.last(),
            /*superseded_by_attempt_id*/ None,
            recorded_at,
        );
        leases.push(active);
        attempts.push(next);
    }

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
    insert_fixture_rows(&mut transaction, &leases, &attempts, recorded_at).await;
    transaction.commit().await.expect("commit seeded history");
    attempts.pop().expect("final active attempt")
}

#[tokio::test]
async fn full_registry_refuses_two_row_takeover_but_keeps_physical_terminal_path() {
    let phase_clock = std::time::Instant::now();
    let temp = TempDir::new().expect("temporary store");
    let owner_number = 203;
    let owner = agent_id(owner_number);
    let store_layout = layout(&temp, &owner);
    let store = CognitiveStore::open(&store_layout)
        .await
        .expect("open store");
    eprintln!(
        "capacity phase opened elapsed_seconds={:.6}",
        phase_clock.elapsed().as_secs_f64()
    );
    let request = LogicalTurnRequest::new(
        "logical-turn:capacity",
        "scope:capacity",
        Sha256Digest::for_bytes(b"logical-capacity"),
    )
    .expect("logical request");
    let head = seed_reader_valid_history(&store, &request).await;
    eprintln!(
        "capacity phase seeded elapsed_seconds={:.6}",
        phase_clock.elapsed().as_secs_f64()
    );
    let before = store
        .inspect_logical_turn(request.clone())
        .await
        .expect("verify full history");
    eprintln!(
        "capacity phase first_full_inspection elapsed_seconds={:.6}",
        phase_clock.elapsed().as_secs_f64()
    );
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
    eprintln!(
        "capacity phase capacity_refusal elapsed_seconds={:.6}",
        phase_clock.elapsed().as_secs_f64()
    );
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
    eprintln!(
        "capacity phase physical_terminal elapsed_seconds={:.6}",
        phase_clock.elapsed().as_secs_f64()
    );
    assert_eq!(terminal.state, LocalLeaseState::RolledBack);
    drop(lease);
    store.close().await;
    eprintln!(
        "capacity phase closed_before_reload elapsed_seconds={:.6}",
        phase_clock.elapsed().as_secs_f64()
    );
    let reopened = CognitiveStore::open(&store_layout)
        .await
        .expect("reopen bounded store");
    eprintln!(
        "capacity phase cold_open elapsed_seconds={:.6}",
        phase_clock.elapsed().as_secs_f64()
    );
    let after = reopened
        .inspect_logical_turn(request)
        .await
        .expect("read complete retained history");
    eprintln!(
        "capacity phase cold_full_inspection elapsed_seconds={:.6}",
        phase_clock.elapsed().as_secs_f64()
    );
    let mut expected = before;
    expected.lease_head = Some(terminal);
    expected.disposition = LogicalTurnInspectionDisposition::TerminalPhysicalLease;
    expected.observed_at_unix_seconds = after.observed_at_unix_seconds;
    assert_eq!(after, expected);
    reopened.close().await;
}
