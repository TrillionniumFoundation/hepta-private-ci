//! Ordinary complete-payload persistence and TaskFlow-reference recovery.
//! This fixture performs only temporary-file/SQLite owner operations. It does
//! not dispatch an effect, run a model, or assert production authorization.

use super::*;
use codex_hepta_cell_roles::RoleIndependentEvaluatorDispositionV1;
use codex_hepta_cell_roles::RoleIndependentEvaluatorReceiptV1;
use codex_hepta_cell_roles::RoleQualificationEvidenceOriginV1;
use codex_hepta_cell_roles::RoleQualificationReceiptV1;
use codex_hepta_contracts::AgentId;
use codex_hepta_fleet::AgentManifest;
use codex_hepta_fleet::FleetRegistry;
use codex_hepta_fleet::ResourceBudget;
use codex_hepta_fleet::WorkspaceBinding;
use codex_hepta_paths::HeptaFleetRoot;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::CellRoleV1;
use pretty_assertions::assert_eq;

fn id(value: &str) -> StableId {
    StableId::new(value).expect("ordinary id")
}

fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

fn agent_id() -> AgentId {
    let value = "018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12";
    AgentId::parse(value).expect("ordinary agent id")
}

fn fence() -> TaskFlowFence {
    let owner_id = "cell-split-role-ledger-owner";
    let owner_epoch = 1;
    let generation = 1;
    let fencing_token = "cell-split-role-ledger-fence".to_string();
    TaskFlowFence::new(agent_id(), owner_id, owner_epoch, generation, fencing_token)
        .expect("ordinary fence")
}

fn role_evidence() -> CellRoleQualificationReplayV1 {
    let mut evaluator = RoleIndependentEvaluatorReceiptV1 {
        cell_id: id(/* value */ "memory-read-cell"),
        generation: Generation::new(/* value */ 1).expect("generation"),
        role: CellRoleV1::MemoryRead,
        evaluator_id: id(/* value */ "independent-evaluator"),
        proposer_id: id(/* value */ "role-proposer"),
        evaluated_receipt_digest: digest(/* value */ "temporary pre-evaluator evidence"),
        disposition: RoleIndependentEvaluatorDispositionV1::InsufficientEvidence,
        evidence_digest: digest(/* value */ "ordinary evaluator evidence"),
        authority: AuthorityPosture::DENY_ALL,
    };
    let mut qualification = RoleQualificationReceiptV1 {
        cell_id: evaluator.cell_id.clone(),
        generation: Generation::new(/* value */ 1).expect("generation"),
        role: CellRoleV1::MemoryRead,
        definition_digest: digest(/* value */ "definition"),
        artifact_receipt_digest: digest(/* value */ "artifact"),
        step_receipt_digest: digest(/* value */ "step"),
        metric_receipt_digest: digest(/* value */ "metric"),
        fault_receipt_digest: digest(/* value */ "fault"),
        evaluator_receipt_digest: evaluator.content_digest(),
        origin: RoleQualificationEvidenceOriginV1::RepositoryQualification,
        authority: AuthorityPosture::DENY_ALL,
    };
    evaluator.evaluated_receipt_digest = qualification.pre_evaluator_evidence_digest();
    qualification.evaluator_receipt_digest = evaluator.content_digest();
    CellRoleQualificationReplayV1 {
        qualification,
        evaluator,
    }
}

fn open_existing(path: &std::path::Path) -> std::fs::File {
    std::fs::OpenOptions::new()
        .read(/* read */ true)
        .write(/* write */ true)
        .open(path)
        .expect("reopen ordinary file")
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn full_role_payload_is_witnessed_referenced_and_recovered_exactly() {
    let temp = tempfile::tempdir().expect("ordinary temporary root");
    let root = temp
        .path()
        .canonicalize()
        .expect("canonical temporary root");
    let fleet_root = HeptaFleetRoot::parse(root.join("fleet")).expect("fleet root");
    let registry = FleetRegistry::initialize(fleet_root.clone()).expect("registry");
    let workspace = root.join("workspace");
    std::fs::create_dir(&workspace).expect("ordinary workspace");
    let workspace = workspace.canonicalize().expect("canonical workspace");
    let manifest = AgentManifest::new(
        agent_id(),
        WorkspaceBinding::new(workspace, &fleet_root).expect("workspace binding"),
        ResourceBudget::local_default(),
    )
    .expect("ordinary manifest");
    let layout = registry
        .register(manifest)
        .expect("register ordinary owner")
        .layout;
    let ledger_path = root.join("role-ledger.bin");
    let witness_path = root.join("role-witness.bin");
    let create = |path: &std::path::Path| {
        std::fs::OpenOptions::new()
            .read(/* read */ true)
            .write(/* write */ true)
            .create_new(/* create_new */ true)
            .open(path)
            .expect("new ordinary owned file")
    };
    let binding = digest(/* value */ "ordinary paired ledger binding");
    let mut ledger = CellSplitLearningLedgerJournalOwnerV1::create(
        create(&ledger_path),
        create(&witness_path),
        binding,
        CELL_SPLIT_MAX_LIFECYCLE_EVENTS,
    )
    .expect("new witnessed owner");
    let split_id = id(/* value */ "split.role-payload");
    let mut journal = CellSplitLifecycleJournalV1::replay(split_id.clone(), Vec::new())
        .expect("empty lifecycle journal");
    journal
        .record_proposal(digest(/* value */ "first ordinary proposal"))
        .expect("first lifecycle record");
    journal
        .record_proposal(digest(/* value */ "ordinary pending observation"))
        .expect("second lifecycle record");
    let evidence = role_evidence();
    let full_payload = evidence.encode_bounded().expect("complete typed evidence");
    assert!(full_payload.len() > CELL_SPLIT_TASKFLOW_TOKEN_BYTES);
    let store = AutomationStore::open(&layout)
        .await
        .expect("ordinary store");
    let owner = CellSplitTaskFlowJournalOwnerV1::new(
        store,
        fence(),
        CellSplitTaskFlowJournalOwnerV1::DEFAULT_LEASE_DURATION_MS,
    )
    .expect("ordinary TaskFlow owner");
    owner
        .commit_async_with_role_qualification_in_ledger(
            &mut ledger,
            &journal,
            &evidence,
            /* now_ms */ 10,
        )
        .await
        .expect("witness before reference publication");
    let records = ledger.ledger().records().expect("actual witnessed records");
    assert_eq!(records.len(), 2);
    assert!(records[0].role_qualification_payload.is_empty());
    assert_eq!(records[1].lifecycle_sequence, journal.events[1].sequence);
    assert_eq!(records[1].role_qualification_payload, full_payload);
    let anchor = ledger.ledger().anchor().expect("ledger anchor");
    assert_eq!(
        ledger.ledger().witness_frontier().expect("witness").anchor,
        anchor
    );
    let first = owner
        .snapshot_with_role_ledger(&split_id, Some(&ledger))
        .await
        .expect("resolved TaskFlow")
        .expect("present TaskFlow");
    assert!(
        first
            .last_wait_token
            .as_deref()
            .expect("reference")
            .starts_with("csl2:")
    );
    assert!(
        first.last_wait_token.as_ref().expect("reference").len() <= CELL_SPLIT_TASKFLOW_TOKEN_BYTES
    );
    assert_eq!(first.role_payloads, vec![full_payload.clone()]);

    // The original ledger API now proves the exact final record on retry.
    ledger
        .commit_with_role_qualification_payload(&journal, &full_payload)
        .expect("exact final-record retry");
    owner
        .commit_async_with_role_qualification_in_ledger(
            &mut ledger,
            &journal,
            &evidence,
            /* now_ms */ 10,
        )
        .await
        .expect("same complete two-owner retry");
    let repeated = owner
        .snapshot_with_role_ledger(&split_id, Some(&ledger))
        .await
        .expect("resolved retry")
        .expect("present retry");
    assert_eq!(repeated.run, first.run);
    assert_eq!(ledger.ledger().anchor().expect("same anchor"), anchor);
    drop(owner);
    drop(ledger);

    let mut recovered = CellSplitLearningLedgerJournalOwnerV1::recover(
        open_existing(&ledger_path),
        open_existing(&witness_path),
        binding,
        CELL_SPLIT_MAX_LIFECYCLE_EVENTS,
    )
    .expect("recover actual paired files");
    let store = AutomationStore::open(&layout)
        .await
        .expect("reopen ordinary store");
    let owner = CellSplitTaskFlowJournalOwnerV1::new(
        store,
        fence(),
        CellSplitTaskFlowJournalOwnerV1::DEFAULT_LEASE_DURATION_MS,
    )
    .expect("reopen TaskFlow owner");
    assert_eq!(
        owner
            .load_async_with_role_ledger(&split_id, &recovered)
            .await
            .expect("complete replay"),
        Some(journal.clone()),
    );
    assert_eq!(
        owner
            .role_qualification_payloads_async_with_ledger(&split_id, &recovered)
            .await
            .expect("actual complete payload"),
        vec![full_payload.clone()],
    );
    recovered
        .commit_with_role_qualification_payload(&journal, &full_payload)
        .expect("recovered exact final-record retry");
    owner
        .commit_async_with_role_qualification_in_ledger(
            &mut recovered,
            &journal,
            &evidence,
            /* now_ms */ 10,
        )
        .await
        .expect("recovered same publication");
    assert_eq!(
        recovered
            .ledger()
            .anchor()
            .expect("unchanged recovered anchor"),
        anchor
    );
}
