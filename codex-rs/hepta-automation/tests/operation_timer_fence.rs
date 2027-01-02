//! Every schedule writer, including the kernel.operations destination, must
//! honor the same durable timer epoch. These tests use real owner SQLite stores.
#![allow(
    clippy::expect_used,
    reason = "integration assertions and fixture setup must fail the test immediately"
)]

use codex_hepta_automation::AutomationError;
use codex_hepta_automation::AutomationSchedule;
use codex_hepta_automation::AutomationStore;
use codex_hepta_automation::AutomationTaskDraft;
use codex_hepta_automation::automation_task_operation_intent;
use codex_hepta_contracts::AgentId;
use codex_hepta_fleet::AgentManifest;
use codex_hepta_fleet::FleetRegistry;
use codex_hepta_fleet::ResourceBudget;
use codex_hepta_fleet::WorkspaceBinding;
use codex_hepta_operations::DestinationApplyDisposition;
use codex_hepta_paths::HeptaAgentLayout;
use codex_hepta_paths::HeptaFleetRoot;
use codex_hepta_types::Generation;
use pretty_assertions::assert_eq;

struct Fixture {
    _directory: tempfile::TempDir,
    layout: HeptaAgentLayout,
}

impl Fixture {
    fn new() -> Self {
        let directory = tempfile::tempdir().expect("directory");
        let root = directory.path().canonicalize().expect("root");
        let fleet = HeptaFleetRoot::parse(root.join("fleet")).expect("fleet root");
        let registry = FleetRegistry::initialize(fleet.clone()).expect("registry");
        let workspace = root.join("workspace");
        std::fs::create_dir(&workspace).expect("workspace");
        let manifest = AgentManifest::new(
            AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12").expect("agent"),
            WorkspaceBinding::new(workspace, &fleet).expect("workspace binding"),
            ResourceBudget::local_default(),
        )
        .expect("manifest");
        let layout = registry.register(manifest).expect("register").layout;
        Self {
            _directory: directory,
            layout,
        }
    }
}

fn draft() -> AutomationTaskDraft {
    AutomationTaskDraft::new(
        "019153a4-3088-7e03-a56a-9b1964f75ddd",
        "bounded owner schedule",
        AutomationSchedule::Once,
        /*first_run_at_ms*/ 20_000,
        /*created_at_ms*/ 10_000,
    )
}

#[tokio::test]
async fn kernel_destination_rejects_new_schedule_while_timer_is_draining() {
    let fixture = Fixture::new();
    let store = AutomationStore::open(&fixture.layout).await.expect("store");
    let draft = draft();
    let intent = automation_task_operation_intent(
        store.owner_agent_id(),
        &draft,
        Generation::new(1).expect("epoch"),
    )
    .expect("intent");
    store.quiesce_timer().await.expect("quiesce");
    assert_eq!(
        store.create_task_from_operation(&intent, &draft).await,
        Err(AutomationError::Conflict)
    );
    assert!(
        store
            .observe_task_operation(&intent)
            .await
            .expect("observation")
            .is_none()
    );
    assert!(store.task(draft.task_id).await.expect("task").is_none());
    // A denied request must not consume the operation identity.
    store.resume_timer().await.expect("resume");
    let applied = store
        .create_task_from_operation(&intent, &draft)
        .await
        .expect("apply");
    assert_eq!(applied.disposition, DestinationApplyDisposition::Applied);
    store.close().await;
}

#[tokio::test]
async fn predecessor_kernel_destination_cannot_write_after_timer_handoff() {
    let fixture = Fixture::new();
    let old = AutomationStore::open(&fixture.layout).await.expect("store");
    let draft = draft();
    let intent = automation_task_operation_intent(
        old.owner_agent_id(),
        &draft,
        Generation::new(1).expect("epoch"),
    )
    .expect("intent");
    old.quiesce_timer().await.expect("quiesce");
    let successor = old.handoff_timer().await.expect("handoff");
    successor.resume_timer().await.expect("resume successor");
    assert_eq!(
        old.create_task_from_operation(&intent, &draft).await,
        Err(AutomationError::TimerFenced)
    );
    assert!(
        successor
            .observe_task_operation(&intent)
            .await
            .expect("no stolen receipt")
            .is_none()
    );
    let applied = successor
        .create_task_from_operation(&intent, &draft)
        .await
        .expect("successor apply");
    assert_eq!(applied.disposition, DestinationApplyDisposition::Applied);
    old.close().await;
    successor.close().await;
}

#[tokio::test]
async fn retirement_blocks_new_effects_after_restart_but_preserves_old_receipts() {
    let fixture = Fixture::new();
    let store = AutomationStore::open(&fixture.layout).await.expect("store");
    let original = draft();
    let intent = automation_task_operation_intent(
        store.owner_agent_id(),
        &original,
        Generation::new(1).expect("epoch"),
    )
    .expect("intent");
    let first = store
        .create_task_from_operation(&intent, &original)
        .await
        .expect("original apply");
    store.quiesce_timer().await.expect("quiesce");
    store.retire_timer().await.expect("retire");
    store.close().await;
    let recovered = AutomationStore::open(&fixture.layout)
        .await
        .expect("reopen");
    let new = draft();
    let next = automation_task_operation_intent(
        recovered.owner_agent_id(),
        &new,
        Generation::new(2).expect("epoch"),
    )
    .expect("new intent");
    assert_eq!(
        recovered.create_task_from_operation(&next, &new).await,
        Err(AutomationError::TimerFenced)
    );
    assert!(
        recovered
            .observe_task_operation(&next)
            .await
            .expect("no receipt")
            .is_none()
    );
    let replay = recovered
        .create_task_from_operation(&intent, &original)
        .await
        .expect("historical read-only replay");
    assert_eq!(
        replay.disposition,
        DestinationApplyDisposition::AlreadyApplied
    );
    assert_eq!(replay.destination_receipt, first.destination_receipt);
    assert_eq!(recovered.list_tasks(10).await.expect("tasks").len(), 1);
    assert_eq!(
        recovered.resume_timer().await,
        Err(AutomationError::TimerFenced)
    );
    recovered.close().await;
}

// Open before the rejected call, on a connection independent of the owner pool.
// A zero busy timeout makes a still-held writer reservation an error instead of
// hiding cleanup behind SQLite's normal five-second lock wait. The owner's
// connection settings and deadlines remain unchanged.
async fn independent_full_sync_writer_probe(
    store: &AutomationStore,
) -> Result<(sqlx::SqlitePool, sqlx::pool::PoolConnection<sqlx::Sqlite>), Box<dyn std::error::Error>>
{
    let root = store.path().parent().ok_or(AutomationError::Corrupt)?;
    let home = codex_utils_absolute_path::AbsolutePathBuf::try_from(root.to_path_buf())?;
    let pool = codex_state::SqliteConfig::from_sqlite_home(home)
        .open_durable_evidence_pool(store.path())
        .await?;
    let mut probe = pool.acquire().await?;
    // Only this independently acquired fixture connection has zero lock wait.
    sqlx::query("PRAGMA busy_timeout = 0")
        .execute(&mut *probe)
        .await?;
    Ok((pool, probe))
}

async fn assert_rejection_released_writer_without_rows(
    probe: &mut sqlx::SqliteConnection,
    draft: &AutomationTaskDraft,
    intent: &codex_hepta_operations::DurableOperationIntentV1,
) -> Result<(), Box<dyn std::error::Error>> {
    use sqlx::Connection;

    let mut transaction = probe.begin_with("BEGIN IMMEDIATE").await?;
    let task_count: i64 =
        sqlx::query_scalar("SELECT COUNT(*) FROM automation_tasks WHERE task_id = ?")
            .bind(draft.task_id.to_string())
            .fetch_one(&mut *transaction)
            .await?;
    let receipt_count: i64 = sqlx::query_scalar(
        "SELECT COUNT(*) FROM destination_operation_dedupe
         WHERE destination = ? AND scope_id = ? AND operation_id = ?",
    )
    .bind(intent.destination.as_str())
    .bind(intent.scope_id.as_str())
    .bind(intent.operation_id.as_str())
    .fetch_one(&mut *transaction)
    .await?;
    assert_eq!((task_count, receipt_count), (0, 0));
    transaction.rollback().await?;
    Ok(())
}

#[tokio::test]
async fn fenced_operation_rejection_releases_writer_before_returning()
-> Result<(), Box<dyn std::error::Error>> {
    let fixture = Fixture::new();
    let predecessor = AutomationStore::open(&fixture.layout).await?;
    let draft = draft();
    let intent = automation_task_operation_intent(
        predecessor.owner_agent_id(),
        &draft,
        Generation::new(predecessor.timer_status().await?.writer_epoch)?,
    )?;
    predecessor.quiesce_timer().await?;
    let successor = predecessor.handoff_timer().await?;
    let current_status = successor.resume_timer().await?;
    let (probe_pool, mut probe) = independent_full_sync_writer_probe(&successor).await?;

    assert_eq!(
        predecessor
            .create_task_from_operation(&intent, &draft)
            .await,
        Err(AutomationError::TimerFenced)
    );
    assert_rejection_released_writer_without_rows(&mut probe, &draft, &intent).await?;
    assert_eq!(successor.timer_status().await?, current_status);

    let applied = successor
        .create_task_from_operation(&intent, &draft)
        .await?;
    assert_eq!(applied.disposition, DestinationApplyDisposition::Applied);
    assert_eq!(
        successor.list_tasks(/*limit*/ 10).await?,
        vec![applied.task.clone()]
    );
    let mut expected_replay = applied;
    expected_replay.disposition = DestinationApplyDisposition::AlreadyApplied;
    assert_eq!(
        predecessor
            .create_task_from_operation(&intent, &draft)
            .await?,
        expected_replay
    );
    probe.close().await?;
    probe_pool.close().await;
    predecessor.close().await;
    successor.close().await;
    Ok(())
}

#[tokio::test]
async fn draining_operation_rejection_releases_writer_before_returning()
-> Result<(), Box<dyn std::error::Error>> {
    let fixture = Fixture::new();
    let store = AutomationStore::open(&fixture.layout).await?;
    let draft = draft();
    let intent = automation_task_operation_intent(
        store.owner_agent_id(),
        &draft,
        Generation::new(store.timer_status().await?.writer_epoch)?,
    )?;
    let draining_status = store.quiesce_timer().await?;
    let (probe_pool, mut probe) = independent_full_sync_writer_probe(&store).await?;

    assert_eq!(
        store.create_task_from_operation(&intent, &draft).await,
        Err(AutomationError::Conflict)
    );
    assert_rejection_released_writer_without_rows(&mut probe, &draft, &intent).await?;
    assert_eq!(store.timer_status().await?, draining_status);

    store.resume_timer().await?;
    let applied = store.create_task_from_operation(&intent, &draft).await?;
    assert_eq!(applied.disposition, DestinationApplyDisposition::Applied);
    assert_eq!(
        store.list_tasks(/*limit*/ 10).await?,
        vec![applied.task.clone()]
    );
    let mut expected_replay = applied;
    expected_replay.disposition = DestinationApplyDisposition::AlreadyApplied;
    assert_eq!(
        store.create_task_from_operation(&intent, &draft).await?,
        expected_replay
    );
    probe.close().await?;
    probe_pool.close().await;
    store.close().await;
    Ok(())
}

async fn assert_timing_rejection_releases_writer(
    invalid: AutomationTaskDraft,
) -> Result<(), Box<dyn std::error::Error>> {
    let fixture = Fixture::new();
    let store = AutomationStore::open(&fixture.layout).await?;
    let status = store.timer_status().await?;
    let generation = Generation::new(status.writer_epoch)?;
    let intent = automation_task_operation_intent(store.owner_agent_id(), &invalid, generation)?;
    assert!(!intent.payload_digest.is_zero());
    let (probe_pool, mut probe) = independent_full_sync_writer_probe(&store).await?;

    assert_eq!(
        store.create_task_from_operation(&intent, &invalid).await,
        Err(AutomationError::Invalid)
    );
    assert_rejection_released_writer_without_rows(&mut probe, &invalid, &intent).await?;
    assert_eq!(store.timer_status().await?, status);

    let mut valid = invalid;
    valid.first_run_at_ms = 20_000;
    valid.created_at_ms = 10_000;
    let valid_intent =
        automation_task_operation_intent(store.owner_agent_id(), &valid, generation)?;
    let applied = store
        .create_task_from_operation(&valid_intent, &valid)
        .await?;
    assert_eq!(applied.disposition, DestinationApplyDisposition::Applied);
    assert_eq!(
        store.list_tasks(/*limit*/ 10).await?,
        vec![applied.task.clone()]
    );
    let mut expected_replay = applied;
    expected_replay.disposition = DestinationApplyDisposition::AlreadyApplied;
    assert_eq!(
        store
            .create_task_from_operation(&valid_intent, &valid)
            .await?,
        expected_replay
    );
    probe.close().await?;
    probe_pool.close().await;
    store.close().await;
    Ok(())
}

#[tokio::test]
async fn first_run_timestamp_rejection_releases_writer_before_returning()
-> Result<(), Box<dyn std::error::Error>> {
    let mut invalid = draft();
    invalid.first_run_at_ms = u64::try_from(i64::MAX)? + 1;
    assert_timing_rejection_releases_writer(invalid).await
}

#[tokio::test]
async fn created_timestamp_rejection_releases_writer_before_returning()
-> Result<(), Box<dyn std::error::Error>> {
    let mut invalid = draft();
    invalid.created_at_ms = u64::try_from(i64::MAX)? + 1;
    assert_timing_rejection_releases_writer(invalid).await
}

#[tokio::test]
async fn task_insert_conflict_releases_writer_without_new_receipt()
-> Result<(), Box<dyn std::error::Error>> {
    use sqlx::Connection;

    let fixture = Fixture::new();
    let store = AutomationStore::open(&fixture.layout).await?;
    let original = draft();
    let original_task = store.create_task(&original).await?;
    let status = store.timer_status().await?;
    let generation = Generation::new(status.writer_epoch)?;
    let intent = automation_task_operation_intent(store.owner_agent_id(), &original, generation)?;
    assert!(store.observe_task_operation(&intent).await?.is_none());
    let (probe_pool, mut probe) = independent_full_sync_writer_probe(&store).await?;

    assert_eq!(
        store.create_task_from_operation(&intent, &original).await,
        Err(AutomationError::Conflict)
    );
    let mut transaction = probe.begin_with("BEGIN IMMEDIATE").await?;
    let task_count: i64 =
        sqlx::query_scalar("SELECT COUNT(*) FROM automation_tasks WHERE task_id = ?")
            .bind(original.task_id.to_string())
            .fetch_one(&mut *transaction)
            .await?;
    let receipt_count: i64 = sqlx::query_scalar(
        "SELECT COUNT(*) FROM destination_operation_dedupe
         WHERE destination = ? AND scope_id = ? AND operation_id = ?",
    )
    .bind(intent.destination.as_str())
    .bind(intent.scope_id.as_str())
    .bind(intent.operation_id.as_str())
    .fetch_one(&mut *transaction)
    .await?;
    assert_eq!((task_count, receipt_count), (1, 0));
    transaction.rollback().await?;
    assert_eq!(
        store.task(original.task_id).await?,
        Some(original_task.clone())
    );
    assert_eq!(store.timer_status().await?, status);
    assert!(store.observe_task_operation(&intent).await?.is_none());

    let next = draft();
    let next_intent = automation_task_operation_intent(store.owner_agent_id(), &next, generation)?;
    let applied = store
        .create_task_from_operation(&next_intent, &next)
        .await?;
    assert_eq!(applied.disposition, DestinationApplyDisposition::Applied);
    assert_eq!(store.task(original.task_id).await?, Some(original_task));
    assert_eq!(store.task(next.task_id).await?, Some(applied.task));
    assert_eq!(store.list_tasks(/*limit*/ 10).await?.len(), 2);
    assert_eq!(
        store.observe_task_operation(&next_intent).await?,
        Some(applied.destination_receipt)
    );
    probe.close().await?;
    probe_pool.close().await;
    store.close().await;
    Ok(())
}
