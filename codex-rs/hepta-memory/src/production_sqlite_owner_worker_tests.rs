//! Actual-owner regression sources. Root must run these with the real O6
//! bridge, locked provider and native HIA policy; no mock result is accepted.
//! These fixtures qualify transport/lifetime only, not production authority.

use super::*;
use crate::cognitive_test_support::agent_id;
use crate::cognitive_test_support::layout;
use cleanup::Counts;
use cleanup::ExitDisposition;
use cleanup::RetainedReason;
use codex_utils_hia_native::sqlite_error_capture::Artifact;
use codex_utils_hia_native::sqlite_error_capture::ResultSnapshot;
use codex_utils_hia_native::sqlite_error_capture::Statement;
use codex_utils_hia_native::sqlite_error_capture::durable::CommitDisposition;
use codex_utils_hia_native::sqlite_error_capture::durable::InsertObservationFacts;
use pretty_assertions::assert_eq;
use protocol::BoundaryKind;
use protocol::OwnedBind;
use protocol::OwnedCell;
use serde::Deserialize;
use sha2::Digest;
use sqlx::Connection;
use sqlx::sqlite::SqliteConnectOptions;
use sqlx::sqlite::SqliteConnection;
use transactions::Transaction;

const LEASE: &str = "owner-worker-lease";
const OCCURRENCE: &str = "owner-worker-occurrence";
const OWNER: &str = "00000000-0000-0000-0000-000000000041";
const DIGEST: &str = "0000000000000000000000000000000000000000000000000000000000000000";

#[derive(Deserialize)]
struct ArtifactInput {
    path: PathBuf,
    bytes: u64,
    sha256: String,
}
#[derive(Deserialize)]
struct ArtifactInputs {
    schema: String,
    frozen_c_sha256: String,
    bridge: ArtifactInput,
    sqlite: ArtifactInput,
    policy: ArtifactInput,
}

fn digest(text: &str) -> [u8; 32] {
    assert_eq!(text.len(), 64);
    let mut result = [0; 32];
    for (index, byte) in result.iter_mut().enumerate() {
        *byte =
            u8::from_str_radix(&text[2 * index..2 * index + 2], /*radix*/ 16).expect("receipt SHA");
    }
    result
}

fn settings(queue_capacity: usize) -> Settings {
    // Parse only owned artifact descriptors here. Loading and all Rc creation
    // occur on the new owner, never on this async caller's executor thread.
    let receipt =
        std::env::var_os("HIA_SQLITE_ERROR_CAPTURE_INPUTS").expect("actual O6 artifact receipt");
    let expected =
        std::env::var("HIA_SQLITE_ERROR_CAPTURE_INPUTS_SHA256").expect("bound receipt SHA");
    let bytes = std::fs::read(receipt).expect("complete actual receipt");
    let actual: [u8; 32] = sha2::Sha256::digest(&bytes).into();
    assert_eq!(actual, digest(&expected));
    let input: ArtifactInputs = serde_json::from_slice(&bytes).expect("original O6 receipt schema");
    assert_eq!(input.schema, "hepta.sqlite-durable-session-artifacts.v6");
    assert_eq!(
        input.frozen_c_sha256,
        "4bf85cf9ce4a769b6d0332db18353a05f60d86509e5fe95da3dd74324932437b"
    );
    let convert = |value: ArtifactInput| Artifact {
        path: value.path,
        bytes: value.bytes,
        sha256: digest(&value.sha256),
    };
    Settings {
        artifacts: Artifacts {
            bridge: convert(input.bridge),
            sqlite: convert(input.sqlite),
            policy: convert(input.policy),
        },
        owner: NonZeroU64::new(/*n*/ 41).unwrap(),
        database: NonZeroU64::new(/*n*/ 73).unwrap(),
        queue_capacity,
        thread_name: "hia-sqlite-owner-o9".to_owned(),
    }
}

struct Fixture {
    _directory: tempfile::TempDir,
    store: CognitiveStore,
    guard: Option<Arc<DurableWriterLock>>,
}

impl Fixture {
    async fn new() -> Self {
        let directory = tempfile::tempdir().expect("fresh database directory");
        let identity = agent_id(/*suffix*/ 227);
        let store = CognitiveStore::open(&layout(&directory, &identity))
            .await
            .expect("original full schema");
        let guard =
            DurableWriterLock::acquire(&store, LEASE).expect("original actual database/lease lock");
        // Explicit fixture precondition for O10's full-capacity path. This is
        // setup only: production retirement never opens or replaces a slot.
        let mut warmed = Vec::new();
        for _ in 0..5 {
            warmed.push(store.pool.acquire().await.expect("original fixture slot"));
        }
        for mut connection in warmed {
            connection.return_to_pool().await;
        }
        Self {
            _directory: directory,
            store,
            guard: Some(guard),
        }
    }

    async fn retire(&mut self) -> RetiredDatabase {
        RetiredDatabase::retire(&self.store, self.guard.take().expect("one real handoff"))
            .await
            .expect("completed retirement with actual guard")
    }

    async fn start(&mut self, queue_capacity: usize) -> Worker {
        Worker::start(settings(queue_capacity), self.retire().await)
            .expect("OS thread spawn")
            .await
            .expect("actual durable native open")
    }

    fn assert_writer_busy(&self) {
        assert!(matches!(
            DurableWriterLock::acquire(&self.store, "other-lease"),
            Err(super::super::ProductionWriterError::WriterBusy)
        ));
    }

    fn assert_writer_released(&self) {
        drop(
            DurableWriterLock::acquire(&self.store, "other-lease")
                .expect("joined known owner released guard"),
        );
    }

    #[expect(
        clippy::disallowed_methods,
        reason = "A separate read-only SQLx connection independently observes committed event rows after native owner operations."
    )]
    async fn count_events(&self) -> i64 {
        let options = SqliteConnectOptions::new()
            .filename(self.store.path())
            .create_if_missing(/*create*/ false)
            .read_only(true);
        let mut reader = SqliteConnection::connect_with(&options)
            .await
            .expect("independent read-only fixture");
        let count = sqlx::query_scalar("SELECT COUNT(*) FROM cognitive_local_events")
            .fetch_one(&mut reader)
            .await
            .expect("read-only result");
        reader.close().await.expect("reader close");
        count
    }
}

fn resource(reply: &Reply) -> ResultSnapshot {
    match reply {
        Reply::Snapshot(value) | Reply::Cancel { result: value, .. } => *value,
        _ => *reply
            .effect()
            .expect("actual effect")
            .result
            .as_ref()
            .expect("actual state"),
    }
}

fn assert_effect(reply: &Reply, request: u64, acknowledgement: u64, sqlite_rc: i32) {
    let effect = reply.effect().expect("actual native effect");
    let result = effect.result.as_ref().expect("actual native snapshot");
    assert_eq!(
        (
            effect.returned,
            result.bridge_status,
            result.semantic_code,
            result.request_event,
            result.acknowledgement_event,
            result.sqlite_rc,
            result.physical_slots_known
        ),
        (0, 0, 0, request, acknowledgement, sqlite_rc, 1)
    );
    assert!(effect.errors.is_ok());
}

fn bindings() -> Vec<OwnedBind> {
    vec![
        OwnedBind::Text(LEASE.to_owned()),
        OwnedBind::Integer(1),
        OwnedBind::Text("event".to_owned()),
        OwnedBind::Text(OCCURRENCE.to_owned()),
        OwnedBind::Text(OWNER.to_owned()),
        OwnedBind::Integer(1),
        OwnedBind::Text("fence".to_owned()),
        OwnedBind::Text("reconcile_committed".to_owned()),
        OwnedBind::Text("{}".to_owned()),
        OwnedBind::Text(DIGEST.to_owned()),
        OwnedBind::Text(DIGEST.to_owned()),
        OwnedBind::Text(DIGEST.to_owned()),
        OwnedBind::Integer(-9),
    ]
}

async fn insert(transaction: &mut Transaction<'_>) -> InsertObservationFacts {
    let prepared = transaction
        .prepare(Statement::InsertEvent, bindings())
        .await
        .expect("prepare delivery");
    assert_effect(
        &prepared, /*request*/ 7, /*acknowledgement*/ 8, /*sqlite_rc*/ 0,
    );
    let stepped = transaction.step().await.expect("step delivery");
    assert_effect(
        &stepped, /*request*/ 10, /*acknowledgement*/ 12, /*sqlite_rc*/ 101,
    );
    let Reply::Step { observation, .. } = &*stepped else {
        panic!("owned INSERT observation");
    };
    assert_eq!(
        (
            observation.version,
            observation.status,
            observation.statement_id,
            observation.changes
        ),
        (1, 1, 10, 1)
    );
    let finalized = transaction.finalize().await.expect("finalize delivery");
    assert_effect(
        &finalized, /*request*/ 14, /*acknowledgement*/ 15, /*sqlite_rc*/ 0,
    );
    *observation
}

fn released(observer: &ExitObserver) -> Counts {
    observer.inspect(|joined| {
        assert!(joined.joined);
        assert!(joined.panic_payload.is_none());
        let owner = joined.owner.as_ref().expect("original owner exit");
        assert_eq!(owner.disposition, ExitDisposition::Released);
        assert!(!owner.commit_unresolved);
        assert!(owner.artifact_error.is_none());
        assert!(owner.exit_boundary_error.is_none());
        owner.retirement.inspect(|retired| {
            assert_eq!(
                (
                    retired.outcome,
                    retired.capacity,
                    retired.captured,
                    retired.closes.len(),
                    retired.pool_close_started,
                    retired.pool_close_returned,
                    retired.guard_retained
                ),
                (
                    retirement::RetirementOutcome::Ready,
                    5,
                    5,
                    5,
                    true,
                    true,
                    false
                )
            );
            assert!(retired.closes.iter().all(|closed| closed.result.is_ok()));
        });
        let state = owner.final_state.as_ref().expect("final native state");
        assert_eq!(
            (
                state.state[5],
                state.state[7],
                state.state[10],
                state.state[14],
                state.physical_slots_known,
                state.connection_slot_live,
                state.statement_slot_live
            ),
            (0, 0, 0, 0, 1, 0, 0)
        );
        owner.counts
    })
}

#[tokio::test]
async fn actual_owner_keeps_loader_and_guard_until_joined_cleanup() {
    fn owned_cross_thread<T: Send + Sync>() {}
    owned_cross_thread::<Reply>();
    let caller = std::thread::current().id();
    let mut fixture = Fixture::new().await;
    let worker = fixture.start(/*queue_capacity*/ 1).await;
    assert!(worker.startup().opened());
    fixture.assert_writer_busy();
    let observer = worker.join();
    let counts = released(&observer);
    assert_eq!(
        (
            counts.begin_requests,
            counts.rollback_requests,
            counts.close_requests
        ),
        (0, 0, 1)
    );
    observer.inspect(|joined| {
        let owner = joined.owner.as_ref().unwrap();
        assert_ne!(owner.owner_thread, caller);
        let link = owner.link.as_ref().expect("actual namespace evidence");
        assert_ne!(link.namespace_id, 0);
        assert_eq!(link.import_owners.len(), 25);
    });
    fixture.assert_writer_released();
}

#[tokio::test]
async fn actual_lost_begin_rolls_back_before_the_next_command() {
    let mut fixture = Fixture::new().await;
    let mut worker = fixture.start(/*queue_capacity*/ 0).await;
    let mut begin = worker.begin();
    assert!(begin.offer().await.unwrap().began());
    drop(begin);
    let observed = worker.take_lost().await.expect("retained BEGIN result");
    let Reply::Lost(Some(lost)) = &*observed else {
        panic!("lost BEGIN capsule");
    };
    assert_eq!(lost.kind, BoundaryKind::Begin);
    assert!(lost.original.began());
    assert!(lost.cleanup[1].as_ref().unwrap().rolled_back());
    let current = resource(&worker.snapshot().await.unwrap());
    assert_eq!(
        (current.state[5], current.state[7], current.state[10]),
        (2, 0, 0)
    );
    let counts = released(&worker.join());
    assert_eq!(
        (
            counts.begin_requests,
            counts.rollback_requests,
            counts.suppressed_drop_rollbacks
        ),
        (1, 1, 0)
    );
    fixture.assert_writer_released();
}

#[tokio::test]
async fn actual_lost_commit_keeps_insert_facts_and_suppresses_exactly_one_drop() {
    let mut fixture = Fixture::new().await;
    let mut worker = fixture.start(/*queue_capacity*/ 0).await;
    let mut transaction = worker.begin().await.expect("actual BEGIN");
    let observation = insert(&mut transaction).await;
    let mut committing = transaction.commit();
    let offered = committing
        .offer()
        .await
        .expect("actual COMMIT offered without ACK");
    assert!(offered.committed());
    drop(committing);
    let record = worker.take_lost().await.unwrap();
    let Reply::Lost(Some(lost)) = &*record else {
        panic!("lost COMMIT retained");
    };
    assert!(lost.suppressed_drop_rollback);
    let Reply::Commit {
        before,
        observation: captured,
        disposition,
        ..
    } = &*lost.original
    else {
        panic!("complete original commit evidence");
    };
    assert_eq!(
        (*captured, *disposition, before.state[7]),
        (Some(observation), CommitDisposition::Committed, 2)
    );
    // A subsequent explicit rollback belongs to a new transaction and must run.
    assert!(
        worker
            .begin()
            .await
            .unwrap()
            .rollback()
            .await
            .unwrap()
            .rolled_back()
    );
    let counts = released(&worker.join());
    assert_eq!(
        (
            counts.begin_requests,
            counts.commit_requests,
            counts.rollback_requests,
            counts.suppressed_drop_rollbacks
        ),
        (2, 1, 1, 1)
    );
    assert_eq!(fixture.count_events().await, 1);
    fixture.assert_writer_released();
}

#[tokio::test]
async fn actual_lost_rollback_suppresses_its_matching_drop_once() {
    let mut fixture = Fixture::new().await;
    let mut worker = fixture.start(/*queue_capacity*/ 0).await;
    let mut rollback = worker.begin().await.unwrap().rollback();
    assert!(rollback.offer().await.unwrap().rolled_back());
    drop(rollback);
    let record = worker.take_lost().await.unwrap();
    let Reply::Lost(Some(lost)) = &*record else {
        panic!("lost ROLLBACK retained");
    };
    assert!(lost.suppressed_drop_rollback);
    assert!(lost.original.rolled_back());
    drop(worker.begin().await.unwrap());
    let counts = released(&worker.join());
    assert_eq!(
        (
            counts.begin_requests,
            counts.rollback_requests,
            counts.suppressed_drop_rollbacks
        ),
        (2, 2, 1)
    );
}

#[tokio::test]
async fn actual_unpolled_boundary_cancel_does_not_enqueue_begin_or_commit() {
    let mut fixture = Fixture::new().await;
    let mut worker = fixture.start(/*queue_capacity*/ 0).await;
    drop(worker.begin());
    let transaction = worker.begin().await.unwrap();
    drop(transaction.commit());
    let counts = released(&worker.join());
    assert_eq!(
        (
            counts.begin_requests,
            counts.commit_requests,
            counts.rollback_requests
        ),
        (1, 0, 1)
    );
}

#[tokio::test]
async fn actual_failed_active_commit_keeps_primary_error_and_requires_drop_rollback() {
    for lose_delivery in [false, true] {
        let mut fixture = Fixture::new().await;
        sqlx::raw_sql("CREATE TABLE owner_parent(id INTEGER PRIMARY KEY); CREATE TABLE owner_child(parent INTEGER REFERENCES owner_parent(id) DEFERRABLE INITIALLY DEFERRED); CREATE TRIGGER owner_deferred AFTER INSERT ON cognitive_local_events BEGIN INSERT INTO owner_child VALUES(31337); END;")
            .execute(&fixture.store.pool).await.expect("fresh deferred foreign-key failure");
        let mut worker = fixture.start(/*queue_capacity*/ 0).await;
        let mut transaction = worker.begin().await.unwrap();
        insert(&mut transaction).await;
        let mut committing = transaction.commit();
        let offered = committing.offer().await.unwrap();
        let Reply::Commit {
            disposition,
            effect,
            ..
        } = &*offered
        else {
            panic!("actual COMMIT result");
        };
        assert_eq!(*disposition, CommitDisposition::FailedStillActive);
        assert_effect(
            &offered, /*request*/ 17, /*acknowledgement*/ 19, /*sqlite_rc*/ 787,
        );
        assert_eq!(effect.errors.as_ref().unwrap()[0].extended, 787);
        if lose_delivery {
            drop(committing);
            let result = worker.take_lost().await.unwrap();
            let Reply::Lost(Some(lost)) = &*result else {
                panic!("failed commit retained");
            };
            assert!(!lost.suppressed_drop_rollback);
            assert!(lost.cleanup[1].as_ref().unwrap().rolled_back());
        } else {
            assert!(!committing.await.unwrap().committed());
        }
        let counts = released(&worker.join());
        assert_eq!(
            (
                counts.commit_requests,
                counts.rollback_requests,
                counts.suppressed_drop_rollbacks
            ),
            (1, 1, 0)
        );
        assert_eq!(fixture.count_events().await, 0);
    }
}

#[tokio::test]
async fn actual_lost_prepare_finalizes_before_transaction_drop_rolls_back() {
    let mut fixture = Fixture::new().await;
    let mut worker = fixture.start(/*queue_capacity*/ 0).await;
    let mut transaction = worker.begin().await.unwrap();
    let mut prepared = transaction.prepare(
        Statement::EventHead,
        vec![OwnedBind::Text(LEASE.to_owned())],
    );
    assert_effect(
        &prepared.offer().await.unwrap(),
        /*request*/ 7,
        /*acknowledgement*/ 8,
        /*sqlite_rc*/ 0,
    );
    drop(prepared);
    drop(transaction);
    let record = worker.take_lost().await.unwrap();
    let Reply::Lost(Some(lost)) = &*record else {
        panic!("lost prepare retained");
    };
    assert_effect(
        lost.cleanup[0].as_ref().unwrap(),
        /*request*/ 14,
        /*acknowledgement*/ 15,
        /*sqlite_rc*/ 0,
    );
    assert!(lost.cleanup[1].as_ref().unwrap().rolled_back());
    let counts = released(&worker.join());
    assert_eq!((counts.finalize_requests, counts.rollback_requests), (1, 1));
}

#[tokio::test]
async fn actual_queue_bound_is_preserved_while_owner_waits_for_ack() {
    let mut fixture = Fixture::new().await;
    let mut worker = fixture.start(/*queue_capacity*/ 1).await;
    let sender = worker.commands.as_ref().unwrap().clone();
    let mut begin = worker.begin();
    assert!(begin.offer().await.unwrap().began());
    let (queued_reply, queued_receiver) = oneshot::channel();
    assert!(
        sender
            .try_send(Message {
                action: Action::Snapshot,
                reply: Some(queued_reply)
            })
            .is_ok()
    );
    let (overflow, _unused) = oneshot::channel();
    assert!(matches!(
        sender.try_send(Message {
            action: Action::Snapshot,
            reply: Some(overflow)
        }),
        Err(flume::TrySendError::Full(_))
    ));
    drop(begin);
    let mut queued = Request::startup(queued_receiver);
    let observed = futures::future::poll_fn(|context| queued.poll_accept(context))
        .await
        .unwrap();
    assert_eq!(resource(&observed).state[7], 0);
    drop(queued);
    drop(sender);
    worker.take_lost().await.unwrap();
    let counts = released(&worker.join());
    assert_eq!((counts.begin_requests, counts.rollback_requests), (1, 1));
}

#[tokio::test]
async fn actual_cancel_keeps_owned_statement_until_finalize_then_rollback() {
    let mut fixture = Fixture::new().await;
    let mut worker = fixture.start(/*queue_capacity*/ 1).await;
    let mut transaction = worker.begin().await.unwrap();
    transaction
        .prepare(
            Statement::EventHead,
            vec![OwnedBind::Text(LEASE.to_owned())],
        )
        .await
        .unwrap();
    let cancelled = transaction.cancel().await.unwrap();
    let current = resource(&cancelled);
    assert_eq!(
        (
            current.state[13],
            current.state[7],
            current.state[10],
            current.connection_slot_live,
            current.statement_slot_live
        ),
        (1, 2, 2, 1, 1)
    );
    assert_effect(
        &transaction.finalize().await.unwrap(),
        /*request*/ 14,
        /*acknowledgement*/ 15,
        /*sqlite_rc*/ 0,
    );
    assert!(transaction.rollback().await.unwrap().rolled_back());
    let counts = released(&worker.join());
    assert_eq!((counts.finalize_requests, counts.rollback_requests), (1, 1));
}

#[tokio::test]
async fn actual_owned_rows_keep_full_bytes_integer_and_null_after_owner_join() {
    let mut fixture = Fixture::new().await;
    // Deliberately corrupt stored text tests transport only. It is not accepted
    // by the original business hash checker, which remains outside this layer.
    let mut seed = fixture.store.pool.acquire().await.unwrap();
    sqlx::raw_sql("PRAGMA ignore_check_constraints=ON; INSERT INTO cognitive_local_events(lease_id,event_sequence,event_id,occurrence_key,owner_agent_id,generation,fencing_token,event_kind,payload_json,payload_sha256,previous_sha256,event_sha256,recorded_at_unix_seconds) VALUES('owner-worker-lease',9223372036854775807,'event','owner-worker-occurrence','00000000-0000-0000-0000-000000000041',1,'fence','reconcile_committed','{}','0','0',CAST(X'61006280FF' AS TEXT),-9); PRAGMA ignore_check_constraints=OFF;")
        .execute(&mut *seed).await.expect("explicit isolated malformed stored text");
    drop(seed);
    let mut worker = fixture.start(/*queue_capacity*/ 1).await;
    let mut transaction = worker.begin().await.unwrap();
    let mut retained = Vec::new();
    for (statement, lease) in [
        (Statement::EventHead, LEASE),
        (Statement::NextEventSequence, LEASE),
        (Statement::NextEventSequence, "absent\0lease"),
    ] {
        transaction
            .prepare(statement, vec![OwnedBind::Text(lease.to_owned())])
            .await
            .unwrap();
        let row = transaction.step().await.unwrap();
        assert_effect(
            &row, /*request*/ 10, /*acknowledgement*/ 11, /*sqlite_rc*/ 100,
        );
        retained.push(row);
        transaction.finalize().await.unwrap();
    }
    transaction.rollback().await.unwrap();
    released(&worker.join());
    let values = retained
        .iter()
        .map(|reply| {
            reply.effect().unwrap().row.as_ref().unwrap().columns[0]
                .as_ref()
                .unwrap()
        })
        .collect::<Vec<_>>();
    assert_eq!(
        values,
        vec![
            &OwnedCell::Text(vec![0x61, 0, 0x62, 0x80, 0xff]),
            &OwnedCell::Integer(i64::MAX),
            &OwnedCell::Null
        ]
    );
}

#[tokio::test]
async fn actual_startup_receiver_loss_closes_and_joins_before_guard_release() {
    let mut fixture = Fixture::new().await;
    let mut starting =
        Worker::start(settings(/*queue_capacity*/ 0), fixture.retire().await).unwrap();
    let observer = starting.observer();
    assert!(starting.offer().await.unwrap().opened());
    fixture.assert_writer_busy();
    drop(starting);
    let counts = released(&observer);
    assert_eq!((counts.begin_requests, counts.close_requests), (0, 1));
    observer.inspect(|value| {
        assert_eq!(
            value.owner.as_ref().unwrap().lost.as_ref().unwrap().kind,
            BoundaryKind::Startup
        )
    });
    fixture.assert_writer_released();
}

#[tokio::test]
async fn actual_retirement_rejects_cursor_identity_and_wrong_database_guard() {
    let fixture = Fixture::new().await;
    let other = Fixture::new().await;
    assert!(
        RetiredDatabase::retire(
            &fixture.store,
            DurableWriterLock::identity_fixture().unwrap()
        )
        .await
        .is_err()
    );
    assert!(
        RetiredDatabase::retire(&fixture.store, Arc::clone(other.guard.as_ref().unwrap()))
            .await
            .is_err()
    );
    assert!(!fixture.store.pool.is_closed());
    fixture.store.pool.close().await;
    other.store.pool.close().await;
}

#[tokio::test]
async fn actual_auto_rollback_disposal_keeps_unknown_and_the_original_guard() {
    let mut fixture = Fixture::new().await;
    sqlx::raw_sql("CREATE TRIGGER owner_force_rollback BEFORE INSERT ON cognitive_local_events BEGIN SELECT RAISE(ROLLBACK, 'owner qualification rollback'); END;")
        .execute(&fixture.store.pool).await.unwrap();
    let mut worker = fixture.start(/*queue_capacity*/ 1).await;
    let mut transaction = worker.begin().await.unwrap();
    transaction
        .prepare(Statement::InsertEvent, bindings())
        .await
        .unwrap();
    let unknown = transaction.step().await.unwrap();
    assert_eq!(
        (
            resource(&unknown).acknowledgement_event,
            resource(&unknown).state[5],
            resource(&unknown).state[7]
        ),
        (25, 4, 5)
    );
    let disposed = transaction.dispose_quarantine().await.unwrap();
    let closed = resource(&disposed);
    assert_eq!(
        (
            closed.acknowledgement_event,
            closed.state[5],
            closed.state[7],
            closed.connection_slot_live,
            closed.statement_slot_live
        ),
        (26, 0, 5, 0, 0)
    );
    drop(transaction);
    assert!(worker.begin().await.is_err());
    let observer = worker.join();
    observer.inspect(|joined| {
        assert!(joined.joined);
        let owner = joined.owner.as_ref().unwrap();
        assert_eq!(
            owner.disposition,
            ExitDisposition::Retained(RetainedReason::UnresolvedTransaction)
        );
        assert_eq!(
            (owner.counts.rollback_requests, owner.counts.close_requests),
            (0, 0)
        );
        assert_eq!(owner.final_state.as_ref().unwrap().state[7], 5);
    });
    fixture.assert_writer_busy();
    assert_eq!(fixture.count_events().await, 0);
}

#[tokio::test]
async fn actual_owner_unwind_keeps_original_panic_payload_and_guard() {
    let mut fixture = Fixture::new().await;
    let worker = fixture.start(/*queue_capacity*/ 1).await;
    let request = worker.request(Action::PanicAfterOpen {
        payload: "exact-o9-owner-panic",
    });
    assert!(matches!(
        Pending::new(request).await,
        Err(DeliveryError::OwnerExited)
    ));
    let observer = worker.join();
    observer.inspect(|joined| {
        assert!(joined.joined);
        assert_eq!(
            joined
                .panic_payload
                .as_ref()
                .unwrap()
                .downcast_ref::<&'static str>(),
            Some(&"exact-o9-owner-panic")
        );
        let owner = joined.owner.as_ref().unwrap();
        assert_eq!(
            owner.disposition,
            ExitDisposition::Retained(RetainedReason::Unwind)
        );
        assert_eq!(
            (
                owner.final_state.as_ref().unwrap().state[5],
                owner.counts.close_requests
            ),
            (2, 0)
        );
    });
    fixture.assert_writer_busy();
}

#[tokio::test]
async fn actual_retirement_waits_for_checked_out_connection_before_handoff() {
    let mut fixture = Fixture::new().await;
    let connection = fixture.store.pool.acquire().await.unwrap();
    let mut retiring = Box::pin(RetiredDatabase::retire(
        &fixture.store,
        fixture.guard.take().unwrap(),
    ));
    assert!(futures::poll!(retiring.as_mut()).is_pending());
    drop(connection);
    let retired = retiring.await.unwrap();
    let worker = Worker::start(settings(/*queue_capacity*/ 1), retired)
        .unwrap()
        .await
        .unwrap();
    released(&worker.join());
    fixture.assert_writer_released();
}

#[tokio::test]
async fn actual_cancelled_retirement_retains_lock_until_process_exit() {
    let mut fixture = Fixture::new().await;
    let connection = fixture.store.pool.acquire().await.unwrap();
    let mut retiring = Box::pin(RetiredDatabase::retire(
        &fixture.store,
        fixture.guard.take().unwrap(),
    ));
    assert!(futures::poll!(retiring.as_mut()).is_pending());
    drop(retiring);
    drop(connection);
    fixture.store.pool.close().await;
    fixture.assert_writer_busy();
}
