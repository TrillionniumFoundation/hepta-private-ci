use std::error::Error;
use std::fs;

use codex_hepta_contracts::AgentId;
use codex_hepta_matrix_protocol::room_project_idempotency_key;
use codex_hepta_matrix_store::InboxAdmissionDraft;
use codex_hepta_matrix_store::InboxDispatchRecord;
use codex_hepta_matrix_store::InboxDraft;
use codex_hepta_matrix_store::InboxRecord;
use codex_hepta_matrix_store::MatrixDurableConfig;
use codex_hepta_matrix_store::MatrixDurableError;
use codex_hepta_matrix_store::MatrixDurableStore;
use codex_hepta_matrix_store::MatrixEventId;
use codex_hepta_matrix_store::MatrixRecoveryDisposition;
use codex_hepta_matrix_store::MatrixRecoveryPurpose;
use codex_hepta_matrix_store::MatrixRoomId;
use codex_hepta_matrix_store::MatrixUserId;
use codex_hepta_matrix_store::RoomBindingDraft;
use codex_hepta_matrix_store::RoomThreadBindingDraft;
use codex_hepta_paths::HeptaAgentLayout;
use codex_hepta_paths::HeptaFleetRoot;
use pretty_assertions::assert_eq;
use tempfile::TempDir;

type TestResult<T = ()> = Result<T, Box<dyn Error>>;

struct Fixture {
    temp: TempDir,
    layout: HeptaAgentLayout,
    store: MatrixDurableStore,
    inbox: InboxRecord,
    dispatch: InboxDispatchRecord,
    attempt: u64,
}

impl Fixture {
    async fn new() -> TestResult<Self> {
        let temp = TempDir::new()?;
        let fleet = temp.path().join("fleet");
        fs::create_dir_all(&fleet)?;
        let agent = AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12")?;
        let layout = HeptaFleetRoot::parse(fleet.canonicalize()?)?
            .layout()
            .agent(&agent);
        let store = MatrixDurableStore::open(&layout, MatrixDurableConfig::default()).await?;
        let room = MatrixRoomId::parse("!turn-recovery:example.test")?;
        store
            .bind_room(&RoomBindingDraft {
                room_id: room.clone(),
                agent_user_id: MatrixUserId::parse("@agent:example.test")?,
                expected_revision: None,
                generation: 1,
                changed_at_ms: 1,
            })
            .await?;
        store
            .bind_room_thread(&RoomThreadBindingDraft {
                room_id: room.clone(),
                binding_revision: 1,
                generation: 1,
                project_id: room_project_idempotency_key(&agent, &room),
                thread_id: Some("persisted-thread".to_string()),
                changed_at_ms: 2,
            })
            .await?;
        let id = MatrixEventId::parse("$turn-recovery")?;
        store
            .ingest_inbox(&InboxDraft {
                event_id: id.clone(),
                room_id: room,
                sender: MatrixUserId::parse("@owner:example.test")?,
                event_type: "m.room.message".to_string(),
                payload: br#"{"msgtype":"m.text","body":"recover"}"#.to_vec(),
                binding_revision: 1,
                generation: 1,
                origin_server_ts_ms: 10,
                received_at_ms: 10,
            })
            .await?;
        let begun = store.begin_inbox_dispatch(&id, /*begun_at_ms*/ 20).await?;
        let dispatch = store
            .record_inbox_admitted(&InboxAdmissionDraft {
                event_id: id.clone(),
                client_user_message_id: begun.client_user_message_id,
                project_id: begun.project_id,
                thread_id: "persisted-thread".to_string(),
                queued_submission_id: None,
                turn_id: "persisted-turn".to_string(),
                admitted_at_ms: 30,
            })
            .await?;
        let inbox = store.inbox(&id).await?.ok_or("inbox missing")?;
        let attempt = store
            .begin_inbox_recovery(&id, MatrixRecoveryPurpose::Scheduled, /*now_ms*/ 40)
            .await?
            .ok_or("attempt missing")?;
        Ok(Self {
            temp,
            layout,
            store,
            inbox,
            dispatch,
            attempt,
        })
    }
}

#[tokio::test]
async fn cursor_survives_restart_but_writes_require_exact_attempt_and_identity() -> TestResult {
    let f = Fixture::new().await?;
    f.store
        .advance_turn_recovery_cursor(
            &f.inbox,
            &f.dispatch,
            f.attempt,
            /*expected*/ None,
            Some("opaque page / one"),
        )
        .await?;
    f.store
        .finish_inbox_recovery(
            &f.inbox.event_id,
            f.attempt,
            MatrixRecoveryDisposition::Ready,
            /*next_attempt_at_ms*/ 41,
        )
        .await?;
    f.store.close().await;
    let store = MatrixDurableStore::open(&f.layout, MatrixDurableConfig::default()).await?;
    let attempt = store
        .begin_inbox_recovery(
            &f.inbox.event_id,
            MatrixRecoveryPurpose::Scheduled,
            /*now_ms*/ 42,
        )
        .await?
        .ok_or("resumed attempt missing")?;
    assert_eq!(
        store
            .turn_recovery_cursor(&f.inbox, &f.dispatch, attempt)
            .await?,
        Some("opaque page / one".to_string())
    );
    assert_eq!(
        store
            .advance_turn_recovery_cursor(
                &f.inbox,
                &f.dispatch,
                f.attempt,
                Some("opaque page / one"),
                Some("stale"),
            )
            .await,
        Err(MatrixDurableError::Conflict)
    );
    assert_eq!(
        store
            .advance_turn_recovery_cursor(
                &f.inbox,
                &f.dispatch,
                attempt,
                /*expected*/ None,
                Some("wrong expected"),
            )
            .await,
        Err(MatrixDurableError::Conflict)
    );
    let mut changed = f.inbox.clone();
    changed.payload.push(b' ');
    assert_eq!(
        store
            .advance_turn_recovery_cursor(
                &changed,
                &f.dispatch,
                attempt,
                Some("opaque page / one"),
                Some("changed input"),
            )
            .await,
        Err(MatrixDurableError::Conflict)
    );
    let mut changed_dispatch = f.dispatch.clone();
    changed_dispatch.turn_id = Some("different-turn".to_string());
    assert_eq!(
        store
            .turn_recovery_cursor(&f.inbox, &changed_dispatch, attempt)
            .await,
        Err(MatrixDurableError::Conflict)
    );
    assert_eq!(
        store
            .turn_recovery_cursor(&f.inbox, &f.dispatch, attempt)
            .await?,
        Some("opaque page / one".to_string())
    );
    assert_eq!(store.inbox(&f.inbox.event_id).await?, Some(f.inbox.clone()));
    assert_eq!(
        store.inbox_dispatch(&f.inbox.event_id).await?,
        Some(f.dispatch.clone())
    );
    store
        .advance_turn_recovery_cursor(
            &f.inbox,
            &f.dispatch,
            attempt,
            Some("opaque page / one"),
            /*next*/ None,
        )
        .await?;
    assert_eq!(
        store
            .turn_recovery_cursor(&f.inbox, &f.dispatch, attempt)
            .await?,
        None
    );
    store.close().await;
    Ok(())
}

#[tokio::test]
async fn invalid_cursor_does_not_change_progress_or_the_dispatch() -> TestResult {
    let f = Fixture::new().await?;
    for cursor in [
        String::new(),
        "line\nfeed".to_string(),
        "unicode\u{0085}control".to_string(),
        "é".repeat(/*n*/ 2_049),
    ] {
        assert_eq!(
            f.store
                .advance_turn_recovery_cursor(
                    &f.inbox,
                    &f.dispatch,
                    f.attempt,
                    /*expected*/ None,
                    Some(&cursor),
                )
                .await,
            Err(MatrixDurableError::Invalid)
        );
    }
    assert_eq!(
        f.store
            .turn_recovery_cursor(&f.inbox, &f.dispatch, f.attempt)
            .await?,
        None
    );
    assert_eq!(
        f.store.inbox_dispatch(&f.inbox.event_id).await?,
        Some(f.dispatch.clone())
    );
    f.store.close().await;
    Ok(())
}

#[tokio::test]
async fn cold_open_rejects_cursor_identity_drift_and_invalid_persisted_cursor() -> TestResult {
    for (statement, value) in [
        ("UPDATE matrix_turn_recovery SET turn_id = ?", "other-turn"),
        (
            "UPDATE matrix_turn_recovery SET cursor = ?",
            "unicode\u{0085}control",
        ),
    ] {
        let f = Fixture::new().await?;
        f.store
            .advance_turn_recovery_cursor(
                &f.inbox,
                &f.dispatch,
                f.attempt,
                /*expected*/ None,
                Some("valid cursor"),
            )
            .await?;
        f.store.close().await;
        let pool = codex_state::SqliteConfig::new_for_testing(
            codex_utils_absolute_path::AbsolutePathBuf::try_from(f.temp.path().to_path_buf())?,
        )
        .open_durable_evidence_pool(f.store.path())
        .await?;
        // Only the test-owned database is changed, with a closed durable store.
        sqlx::query(statement).bind(value).execute(&pool).await?;
        pool.close().await;
        assert!(matches!(
            MatrixDurableStore::open(&f.layout, MatrixDurableConfig::default()).await,
            Err(MatrixDurableError::Corrupt)
        ));
    }
    Ok(())
}
