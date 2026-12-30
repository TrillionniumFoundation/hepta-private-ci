use std::fs;
use std::sync::mpsc;
use std::time::Duration;

use codex_hepta_contracts::AgentId;
use codex_hepta_matrix_protocol::room_project_idempotency_key;
use codex_hepta_matrix_store::InboxAdmissionDraft;
use codex_hepta_matrix_store::InboxDispatchRecord;
use codex_hepta_matrix_store::InboxDispatchState;
use codex_hepta_matrix_store::InboxDraft;
use codex_hepta_matrix_store::InboxQueuedDraft;
use codex_hepta_matrix_store::MatrixDurableConfig;
use codex_hepta_matrix_store::MatrixDurableError;
use codex_hepta_matrix_store::MatrixDurableStore;
use codex_hepta_matrix_store::MatrixEventId;
use codex_hepta_matrix_store::MatrixRoomId;
use codex_hepta_matrix_store::MatrixUserId;
use codex_hepta_matrix_store::RoomBindingDraft;
use codex_hepta_matrix_store::RoomThreadBindingDraft;
use codex_hepta_paths::HeptaAgentLayout;
use codex_hepta_paths::HeptaFleetRoot;
use codex_state::SqliteConfig;
use codex_utils_absolute_path::AbsolutePathBuf;
use pretty_assertions::assert_eq;
use sqlx::SqlitePool;
use tempfile::TempDir;

type TestResult<T = ()> = Result<T, Box<dyn std::error::Error>>;
type AdmissionResult = Result<InboxDispatchRecord, MatrixDurableError>;

struct Fixture {
    _temp: TempDir,
    layout: HeptaAgentLayout,
    store: MatrixDurableStore,
    writer_pool: SqlitePool,
    room: MatrixRoomId,
    admission: InboxAdmissionDraft,
}

impl Fixture {
    async fn new() -> TestResult<Self> {
        let temp = TempDir::new()?;
        let root = temp.path().join("fleet");
        fs::create_dir(&root)?;
        let agent = AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12")?;
        let layout = HeptaFleetRoot::parse(root.canonicalize()?)?
            .layout()
            .agent(&agent);
        let store = MatrixDurableStore::open(&layout, MatrixDurableConfig::default()).await?;
        let room = MatrixRoomId::parse("!admission-writer:example.test")?;
        store
            .bind_room(&RoomBindingDraft {
                room_id: room.clone(),
                agent_user_id: MatrixUserId::parse("@agent:example.test")?,
                expected_revision: None,
                generation: 1,
                changed_at_ms: 1,
            })
            .await?;
        let project_id = room_project_idempotency_key(&agent, &room);
        store
            .bind_room_thread(&RoomThreadBindingDraft {
                room_id: room.clone(),
                binding_revision: 1,
                generation: 1,
                project_id: project_id.clone(),
                thread_id: Some("thread-admission".to_string()),
                changed_at_ms: 2,
            })
            .await?;
        let event_id = MatrixEventId::parse("$admission-writer")?;
        store
            .ingest_inbox(&InboxDraft {
                event_id: event_id.clone(),
                room_id: room.clone(),
                sender: MatrixUserId::parse("@owner:example.test")?,
                event_type: "m.room.message".to_string(),
                payload: b"admit once".to_vec(),
                binding_revision: 1,
                generation: 1,
                origin_server_ts_ms: 10,
                received_at_ms: 11,
            })
            .await?;
        let begun = store
            .begin_inbox_dispatch(&event_id, /*begun_at_ms*/ 12)
            .await?;
        assert_eq!(begun.state, InboxDispatchState::Begun);
        let admission = InboxAdmissionDraft {
            event_id,
            client_user_message_id: begun.client_user_message_id,
            project_id,
            thread_id: "thread-admission".to_string(),
            queued_submission_id: None,
            turn_id: "turn-admission".to_string(),
            admitted_at_ms: 20,
        };
        // A separate writer opens only this already initialized temporary DB.
        let path = store.path();
        assert!(fs::symlink_metadata(path)?.file_type().is_file());
        let parent = path
            .parent()
            .ok_or_else(|| std::io::Error::other("fixture parent missing"))?;
        let sqlite_home = AbsolutePathBuf::try_from(parent.to_path_buf())?;
        let writer_pool = SqliteConfig::from_sqlite_home(sqlite_home)
            .open_durable_evidence_pool(path)
            .await?;
        Ok(Self {
            _temp: temp,
            layout,
            store,
            writer_pool,
            room,
            admission,
        })
    }

    async fn queue(&mut self) -> TestResult {
        let queued_submission_id = "queued-admission".to_string();
        let queued = self
            .store
            .record_inbox_queued(&InboxQueuedDraft {
                event_id: self.admission.event_id.clone(),
                client_user_message_id: self.admission.client_user_message_id.clone(),
                project_id: self.admission.project_id.clone(),
                thread_id: self.admission.thread_id.clone(),
                queued_submission_id: queued_submission_id.clone(),
                queued_at_ms: 15,
            })
            .await?;
        assert_eq!(queued.state, InboxDispatchState::Queued);
        self.admission.queued_submission_id = Some(queued_submission_id);
        Ok(())
    }

    async fn change_count(&self) -> TestResult<i64> {
        Ok(sqlx::query_scalar("SELECT COUNT(*) FROM change_log")
            .fetch_one(&self.writer_pool)
            .await?)
    }

    fn spawn_admission(
        &self,
    ) -> (
        tokio::task::JoinHandle<()>,
        mpsc::Receiver<()>,
        mpsc::Receiver<AdmissionResult>,
    ) {
        let store = self.store.clone();
        let request = self.admission.clone();
        let (started_tx, started_rx) = mpsc::channel();
        let (result_tx, result_rx) = mpsc::channel();
        let task = tokio::spawn(async move {
            started_tx.send(()).expect("start receiver");
            result_tx
                .send(store.record_inbox_admitted(&request).await)
                .expect("admission receiver");
        });
        (task, started_rx, result_rx)
    }
}

async fn assert_serialized_admission(fixture: Fixture) -> TestResult {
    let original = fixture
        .store
        .inbox_dispatch(&fixture.admission.event_id)
        .await?
        .ok_or("missing original dispatch")?;
    let expected = InboxDispatchRecord {
        state: InboxDispatchState::Admitted,
        thread_id: Some(fixture.admission.thread_id.clone()),
        queued_submission_id: fixture.admission.queued_submission_id.clone(),
        turn_id: Some(fixture.admission.turn_id.clone()),
        updated_at_ms: fixture.admission.admitted_at_ms,
        ..original
    };
    let changes_before = fixture.change_count().await?;
    let mut writer = fixture.writer_pool.begin_with("BEGIN IMMEDIATE").await?;
    let updated = sqlx::query("UPDATE room_bindings SET changed_at_ms = 3 WHERE room_id = ?")
        .bind(fixture.room.as_str())
        .execute(&mut *writer)
        .await?;
    assert_eq!(updated.rows_affected(), 1);

    // The owner already has a free connection and a bound thread. With a
    // deferred transaction its reads can pass, but the admitted UPDATE cannot.
    let (task, started, result) = fixture.spawn_admission();
    started.recv_timeout(Duration::from_secs(2))?;
    let while_writer_held = result.recv_timeout(Duration::from_millis(100));
    writer.commit().await?;
    task.await?;
    assert!(
        matches!(while_writer_held, Err(mpsc::RecvTimeoutError::Timeout)),
        "admission must wait for the existing writer: {while_writer_held:?}"
    );
    let admitted = result.recv_timeout(Duration::from_secs(2))??;
    assert_eq!(admitted, expected);
    assert_eq!(fixture.change_count().await?, changes_before + 1);
    assert_eq!(
        fixture
            .store
            .record_inbox_admitted(&fixture.admission)
            .await?,
        admitted
    );
    assert_eq!(fixture.change_count().await?, changes_before + 1);
    fixture.store.close().await;
    fixture.writer_pool.close().await;
    let reopened =
        MatrixDurableStore::open(&fixture.layout, MatrixDurableConfig::default()).await?;
    assert_eq!(
        reopened.inbox_dispatch(&fixture.admission.event_id).await?,
        Some(admitted)
    );
    reopened.close().await;
    Ok(())
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn begun_admission_waits_for_writer_and_commits_once() -> TestResult {
    assert_serialized_admission(Fixture::new().await?).await
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn queued_admission_waits_for_writer_and_commits_once() -> TestResult {
    let mut fixture = Fixture::new().await?;
    fixture.queue().await?;
    assert_serialized_admission(fixture).await
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn admission_rechecks_binding_after_waiting_for_writer() -> TestResult {
    let fixture = Fixture::new().await?;
    let before = fixture
        .store
        .inbox_dispatch(&fixture.admission.event_id)
        .await?;
    let changes_before = fixture.change_count().await?;
    let mut writer = fixture.writer_pool.begin_with("BEGIN IMMEDIATE").await?;
    let updated = sqlx::query(
        "UPDATE room_bindings
         SET revision = 2, generation = 2, changed_at_ms = 19 WHERE room_id = ?",
    )
    .bind(fixture.room.as_str())
    .execute(&mut *writer)
    .await?;
    assert_eq!(updated.rows_affected(), 1);

    let (task, started, result) = fixture.spawn_admission();
    started.recv_timeout(Duration::from_secs(2))?;
    let while_writer_held = result.recv_timeout(Duration::from_millis(100));
    writer.commit().await?;
    task.await?;
    assert!(
        matches!(while_writer_held, Err(mpsc::RecvTimeoutError::Timeout)),
        "admission must not use the pre-writer binding: {while_writer_held:?}"
    );
    assert_eq!(
        result.recv_timeout(Duration::from_secs(2))?,
        Err(MatrixDurableError::AccessDenied)
    );
    assert_eq!(
        fixture
            .store
            .inbox_dispatch(&fixture.admission.event_id)
            .await?,
        before
    );
    assert_eq!(fixture.change_count().await?, changes_before);
    fixture.store.close().await;
    fixture.writer_pool.close().await;
    Ok(())
}
