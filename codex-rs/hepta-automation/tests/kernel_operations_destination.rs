#![allow(
    clippy::expect_used,
    reason = "integration assertions and fixture setup must fail the test immediately"
)]

use codex_hepta_automation::AutomationError;
use codex_hepta_automation::AutomationSchedule;
use codex_hepta_automation::AutomationStore;
use codex_hepta_automation::AutomationTaskDraft;
use codex_hepta_automation::standalone_automation_task_operation_intent;
use codex_hepta_contracts::AgentId;
use codex_hepta_fleet::AgentManifest;
use codex_hepta_fleet::FleetRegistry;
use codex_hepta_fleet::ResourceBudget;
use codex_hepta_fleet::WorkspaceBinding;
use codex_hepta_operations::DestinationApplyDisposition;
use codex_hepta_paths::HeptaAgentLayout;
use codex_hepta_paths::HeptaFleetRoot;
use codex_hepta_types::Generation;

const AGENT_ID: &str = "018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12";
const THREAD_ID: &str = "019153a4-3088-7e03-a56a-9b1964f75ddd";

struct Fixture {
    _temp: tempfile::TempDir,
    layout: HeptaAgentLayout,
}

impl Fixture {
    fn new() -> Self {
        let temp = tempfile::tempdir().expect("temp root");
        let root = temp.path().canonicalize().expect("canonical temp root");
        let fleet_root = HeptaFleetRoot::parse(root.join("fleet")).expect("fleet root");
        let registry = FleetRegistry::initialize(fleet_root.clone()).expect("fleet registry");
        let workspace = root.join("workspace");
        std::fs::create_dir(&workspace).expect("workspace");
        let workspace = workspace.canonicalize().expect("canonical workspace");
        let agent_id = AgentId::parse(AGENT_ID).expect("agent id");
        let manifest = AgentManifest::new(
            agent_id,
            WorkspaceBinding::new(workspace, &fleet_root).expect("workspace binding"),
            ResourceBudget::local_default(),
        )
        .expect("manifest");
        let layout = registry.register(manifest).expect("register agent").layout;
        Self {
            _temp: temp,
            layout,
        }
    }
}

fn generation(value: u64) -> Generation {
    Generation::new(value).expect("generation")
}

fn draft() -> AutomationTaskDraft {
    AutomationTaskDraft::new(
        THREAD_ID,
        "create a durable bounded automation task",
        AutomationSchedule::FixedInterval { interval_ms: 5_000 },
        /*first_run_at_ms*/ 20_000,
        /*created_at_ms*/ 10_000,
    )
}

#[tokio::test]
async fn exact_operation_replay_returns_one_task_and_one_destination_receipt() {
    let fixture = Fixture::new();
    let store = AutomationStore::open(&fixture.layout).await.expect("open");
    let draft = draft();
    let operation = standalone_automation_task_operation_intent(
        store.owner_agent_id(),
        &draft,
        generation(/*value*/ 7),
    )
    .expect("operation");

    let first = store
        .create_task_from_standalone_qualification_operation(&operation, &draft)
        .await
        .expect("first create");
    assert_eq!(first.disposition, DestinationApplyDisposition::Applied);

    let replay = store
        .create_task_from_standalone_qualification_operation(&operation, &draft)
        .await
        .expect("exact replay");
    assert_eq!(
        replay.disposition,
        DestinationApplyDisposition::AlreadyApplied
    );
    assert_eq!(replay.task, first.task);
    assert_eq!(replay.destination_receipt, first.destination_receipt);
    assert_eq!(store.list_tasks(/*limit*/ 10).await.expect("list").len(), 1);
}

#[tokio::test]
async fn same_operation_identity_with_changed_task_payload_conflicts() {
    let fixture = Fixture::new();
    let store = AutomationStore::open(&fixture.layout).await.expect("open");
    let draft = draft();
    let operation = standalone_automation_task_operation_intent(
        store.owner_agent_id(),
        &draft,
        generation(/*value*/ 7),
    )
    .expect("operation");
    store
        .create_task_from_standalone_qualification_operation(&operation, &draft)
        .await
        .expect("first create");

    let mut changed = draft.clone();
    changed.prompt = "changed semantic payload".to_owned();
    let changed_operation = standalone_automation_task_operation_intent(
        store.owner_agent_id(),
        &changed,
        generation(/*value*/ 7),
    )
    .expect("changed operation");
    assert_eq!(changed_operation.operation_id, operation.operation_id);
    assert_ne!(changed_operation.payload_digest, operation.payload_digest);
    assert_eq!(
        store
            .create_task_from_standalone_qualification_operation(&changed_operation, &changed)
            .await,
        Err(AutomationError::Conflict)
    );
    assert_eq!(store.list_tasks(/*limit*/ 10).await.expect("list").len(), 1);
}

#[tokio::test]
async fn mismatched_destination_or_scope_is_denied_before_domain_mutation() {
    let fixture = Fixture::new();
    let store = AutomationStore::open(&fixture.layout).await.expect("open");
    let draft = draft();
    let mut operation = standalone_automation_task_operation_intent(
        store.owner_agent_id(),
        &draft,
        generation(/*value*/ 7),
    )
    .expect("operation");
    operation.destination =
        codex_hepta_types::StableId::new("cognitive.store").expect("different destination");
    assert_eq!(
        store
            .create_task_from_standalone_qualification_operation(&operation, &draft)
            .await,
        Err(AutomationError::AccessDenied)
    );
    assert!(
        store
            .list_tasks(/*limit*/ 10)
            .await
            .expect("list")
            .is_empty()
    );
}

#[tokio::test]
async fn destination_dedupe_and_task_survive_store_reopen() {
    let fixture = Fixture::new();
    let draft = draft();
    let store = AutomationStore::open(&fixture.layout).await.expect("open");
    let operation = standalone_automation_task_operation_intent(
        store.owner_agent_id(),
        &draft,
        generation(/*value*/ 7),
    )
    .expect("operation");
    let first = store
        .create_task_from_standalone_qualification_operation(&operation, &draft)
        .await
        .expect("first create");
    store.close().await;

    let reopened = AutomationStore::open(&fixture.layout)
        .await
        .expect("reopen");
    let replay = reopened
        .create_task_from_standalone_qualification_operation(&operation, &draft)
        .await
        .expect("replay after reopen");
    assert_eq!(
        replay.disposition,
        DestinationApplyDisposition::AlreadyApplied
    );
    assert_eq!(replay.task, first.task);
    assert_eq!(replay.destination_receipt, first.destination_receipt);
}

#[tokio::test]
async fn empty_task_recovery_preserves_destination_and_checks_page_limit()
-> Result<(), Box<dyn std::error::Error>> {
    let f = Fixture::new();
    let destination = AutomationStore::open(&f.layout).await?;
    let source = codex_hepta_operations::standalone_sqlite_qualification::StandaloneSqliteOperationStore::open(
        &f.layout.agent_root().join("source.sqlite3"),
    )
    .await?;
    let observer = codex_hepta_types::StableId::new("fixture:observer")?;
    let g = generation(1);
    let page = destination
        .reconcile_standalone_qualification_task_operation_page(&source, &observer, g, None, 1)
        .await?;
    assert_eq!(
        page,
        codex_hepta_automation::StandaloneTaskOperationRecoveryPage::default()
    );
    let invalid = destination
        .reconcile_standalone_qualification_task_operation_page(&source, &observer, g, None, 0)
        .await;
    assert_eq!(invalid, Err(AutomationError::Invalid));
    assert!(destination.list_tasks(1).await?.is_empty());
    source.close().await;
    Ok(())
}
