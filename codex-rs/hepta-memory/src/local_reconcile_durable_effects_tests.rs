//! Root-only HIA -> borrowed same-session -> actual fixed SQL1 qualification.
//! These deliberately stop before row-chain service migration. They are not a
//! full reconcile transaction, writer switchover, crash or cancellation proof.
use super::*;
use crate::CognitiveStore;
use crate::LocalLeaseAcquire;
use crate::cognitive_test_support::agent_id;
use crate::cognitive_test_support::layout;
use crate::local_sqlite_durable_profile::native_tests as actual;
use pretty_assertions::assert_eq;

enum FixtureRows {
    One,
    CapacityOverflow,
}

async fn fixture(rows: FixtureRows) -> (tempfile::TempDir, LocalLeaseOutbox, std::path::PathBuf) {
    let directory = tempfile::TempDir::new().expect("fresh fixture only");
    let identity = agent_id(/*suffix*/ 219);
    let store = CognitiveStore::open(&layout(&directory, &identity))
        .await
        .expect("original store/schema");
    let owner = match store
        .acquire_local_lease("lease", /*generation*/ 1, "fence")
        .await
        .expect("original lease fixture")
    {
        LocalLeaseAcquire::Acquired(owner) | LocalLeaseAcquire::Replay(owner) => owner,
    };
    if matches!(rows, FixtureRows::CapacityOverflow) {
        let mut transaction = store
            .pool
            .begin_with("BEGIN IMMEDIATE")
            .await
            .expect("one fixture setup writer");
        for index in 2..=4097_i64 {
            // SQL-valid, intentionally invalid chain/owner facts. They must
            // not be decoded before the original complete-fetch capacity check.
            sqlx::query("INSERT INTO cognitive_local_leases (lease_id, lease_sequence, owner_agent_id, generation, fencing_token, state, previous_sha256, lease_sha256, recorded_at_unix_seconds) VALUES (?, ?, ?, 1, 'fixture-fence', 'active', ?, ?, 1)")
                .bind("lease").bind(index)
                .bind("00000000-0000-0000-0000-000000000999")
                .bind("0000000000000000000000000000000000000000000000000000000000000000")
                .bind(format!("{index:064x}"))
                .execute(&mut *transaction).await.expect("fixed capacity fixture");
        }
        transaction
            .commit()
            .await
            .expect("fixture complete before native writer");
    }
    let path = store.path().canonicalize().expect("same concrete database");
    store.pool.close().await;
    // This fixture explicitly retires the original SQLx pool before opening
    // the C session. Production factory/lock transfer remains unimplemented.
    (directory, owner, path)
}

fn prefix(attempt: &mut DurableEffectContinuation<'_>) {
    assert_eq!(attempt.next().unwrap().action, 1);
    attempt
        .complete_original_service(|_| {
            super::super::validate_text("occurrence", "occurrence key", /*max_bytes*/ 512)
        })
        .unwrap();
    assert_eq!(attempt.next().unwrap().action, 2);
    attempt
        .complete_original_service(|_| {
            super::super::validate_text("{}", "reconciliation payload", /*max_bytes*/ 65_536)
        })
        .unwrap();
    assert_eq!(attempt.next().unwrap().action, 3);
    attempt
        .complete_original_service(|frame| {
            let digest = super::super::Sha256Digest::for_bytes(b"{}");
            frame.span(/*index*/ 7, digest.as_str().as_bytes());
            Ok(())
        })
        .unwrap();
    assert_eq!(attempt.next().unwrap().action, 4);
    let begin = attempt.begin(UnlockNotify::Disabled).unwrap();
    assert_eq!(begin.result.as_ref().unwrap().acknowledgement_event, 5);
    let action = attempt.next().unwrap();
    assert_eq!((action.action, action.sql_id), (5, 1));
}

#[tokio::test]
async fn actual_hia_continuation_selects_same_durable_session_sql1_once() {
    let (_directory, owner, path) = fixture(FixtureRows::One).await;
    let library = actual::library();
    let mut session = actual::open(&library, &path);
    {
        let mut attempt = DurableEffectContinuation::attach(
            &owner,
            &mut session,
            "occurrence".into(),
            LocalReconcileOutcome::Committed,
            NonZeroU64::new(/*n*/ 41).unwrap(),
        )
        .unwrap();
        prefix(&mut attempt);
        attempt.read(UnlockNotify::Disabled).unwrap();
        assert!(
            attempt.read(UnlockNotify::Disabled).is_err(),
            "same HIA action cannot run twice"
        );
        let query = attempt.pending_query().unwrap();
        assert!(matches!(&query.value, Ok(QueryValue::Rows)));
        assert_eq!(query.trace.rows.len(), 1);
        assert_eq!(query.trace.steps.len(), 2);
        assert_eq!(query.trace.steps[0].result.as_ref().unwrap().sqlite_rc, 100);
        assert_eq!(query.trace.steps[1].result.as_ref().unwrap().sqlite_rc, 101);
        assert!(cleanup_ready(&query.trace));
        assert!(
            attempt.next().is_err(),
            "original row service has not completed"
        );
        // Stop here. No fake row validation is supplied to continue toward COMMIT.
    }
    actual::call(&mut session, Call::Rollback, /*ack*/ 22);
    actual::close(&mut session);
    session.destroy().unwrap();
    library.verify_artifacts().unwrap();
}

#[tokio::test]
async fn actual_complete_4097_row_fetch_keeps_capacity_before_any_row_decoder() {
    let (_directory, owner, path) = fixture(FixtureRows::CapacityOverflow).await;
    let library = actual::library();
    let mut session = actual::open(&library, &path);
    {
        let mut attempt = DurableEffectContinuation::attach(
            &owner,
            &mut session,
            "occurrence".into(),
            LocalReconcileOutcome::Committed,
            NonZeroU64::new(/*n*/ 41).unwrap(),
        )
        .unwrap();
        prefix(&mut attempt);
        attempt.read(UnlockNotify::Disabled).unwrap();
        let trace = attempt
            .complete_query(|_, _, _| panic!("capacity must precede every row decoder"))
            .unwrap();
        assert_eq!(trace.rows.len(), 4097);
        assert_eq!(trace.steps.len(), 4098);
        let next = attempt.next().unwrap();
        assert_eq!((next.action, next.error), (0, 1));
        let original = attempt
            .terminal_error(LocalOutcomeState::Queued, None)
            .unwrap();
        assert!(
            matches!(original, LocalLeaseOutboxError::Corrupt(ref detail)
            if detail == "lease journal exceeds 4096 rows")
        );
    }
    actual::call(&mut session, Call::Rollback, /*ack*/ 22);
    actual::close(&mut session);
    session.destroy().unwrap();
    library.verify_artifacts().unwrap();
}

#[test]
fn raw_insert_count_zero_one_or_many_are_not_new_acceptance_predicates() {
    let mut observation = InsertObservationFacts {
        version: 1,
        status: 1,
        statement_id: 10,
        ..Default::default()
    };
    observation.accepted_pending_state[0] = 1;
    observation.accepted_pending_state[10] = 3;
    observation.accepted_pending_state[14] = 7;
    for changes in [0, 1, 2, i32::MAX as i64] {
        observation.changes = changes;
        assert!(insert_observation_complete(Some(&observation)));
    }
    observation.status = 2;
    observation.changes = -1;
    assert!(!insert_observation_complete(Some(&observation)));
    assert!(!insert_observation_complete(None));
}
