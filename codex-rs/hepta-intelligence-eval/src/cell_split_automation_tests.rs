use super::*;
use crate::CellSplitCanaryReceiptInputV1;
use crate::CellSplitEvaluationDispositionV1;
use codex_hepta_contracts::AgentId;
use codex_hepta_fleet::AgentManifest;
use codex_hepta_fleet::FleetRegistry;
use codex_hepta_fleet::ResourceBudget;
use codex_hepta_fleet::WorkspaceBinding;
use codex_hepta_paths::HeptaFleetRoot;
use codex_hepta_types::CellBundleBindingV1;
use codex_hepta_types::CellBundleInheritanceV1;
use codex_hepta_types::CellBundleModeV1;
use codex_hepta_types::CellCachePolicyV1;
use codex_hepta_types::CellChildPortBindingV1;
use codex_hepta_types::CellChildV1;
use codex_hepta_types::CellParentDispositionV1;
use codex_hepta_types::CellParentRetirementPlanV1;
use codex_hepta_types::CellPortCompatibilityV1;
use codex_hepta_types::CellResourceDeltaV1;
use codex_hepta_types::CellRouteModeV1;
use codex_hepta_types::CellSplitEvaluationBindingV1;
use codex_hepta_types::CellStateSplitPlanV1;
use codex_hepta_types::CellStateTransformKindV1;
use codex_hepta_types::CellStateTransformV1;
use codex_hepta_types::Generation;

fn id(value: &str) -> StableId {
    StableId::new(value).expect("test id")
}

fn digest(seed: u8) -> Digest32 {
    Digest32::from_array([seed; 32])
}

fn transform(seed: u8, kind: CellStateTransformKindV1) -> CellStateTransformV1 {
    CellStateTransformV1 {
        kind,
        source_schema_digest: digest(seed),
        target_schema_digest: digest(seed + 1),
        mapping_digest: match kind {
            CellStateTransformKindV1::Partition | CellStateTransformKindV1::Custom => {
                digest(seed + 2)
            }
            CellStateTransformKindV1::Copy | CellStateTransformKindV1::Reset => Digest32::ZERO,
        },
    }
}

fn split() -> CellSplitV1 {
    let children = vec![
        CellChildV1 {
            child_cell_id: id("cell.a"),
            child_generation: Generation::new(/*value*/ 8).expect("generation"),
            child_scope_digest: digest(/*seed*/ 10),
            lineage_digest: digest(/*seed*/ 17),
            child_definition_digest: digest(/*seed*/ 11),
            child_bundle_digest: digest(/*seed*/ 12),
            dataset_partition_digest: digest(/*seed*/ 13),
            task_objective_digest: digest(/*seed*/ 14),
            route_predicate_digest: digest(/*seed*/ 15),
            fallback_route_digest: digest(/*seed*/ 16),
            route_mode: CellRouteModeV1::Exclusive,
        },
        CellChildV1 {
            child_cell_id: id("cell.b"),
            child_generation: Generation::new(/*value*/ 8).expect("generation"),
            child_scope_digest: digest(/*seed*/ 20),
            lineage_digest: digest(/*seed*/ 27),
            child_definition_digest: digest(/*seed*/ 21),
            child_bundle_digest: digest(/*seed*/ 22),
            dataset_partition_digest: digest(/*seed*/ 23),
            task_objective_digest: digest(/*seed*/ 24),
            route_predicate_digest: digest(/*seed*/ 25),
            fallback_route_digest: digest(/*seed*/ 26),
            route_mode: CellRouteModeV1::Exclusive,
        },
    ];
    let bundles = children
        .iter()
        .enumerate()
        .map(|(index, child)| CellBundleBindingV1 {
            child_cell_id: child.child_cell_id.clone(),
            base_digest: digest(/*seed*/ 30),
            organ_adapter_digest: digest(/*seed*/ 40),
            cell_adapter_digest: digest(50 + index as u8),
            head_digest: digest(60 + index as u8),
            compatibility_digest: digest(70 + index as u8),
        })
        .collect();
    let ports = children
        .iter()
        .enumerate()
        .map(|(index, child)| CellChildPortBindingV1 {
            child_cell_id: child.child_cell_id.clone(),
            input_port_digest: digest(80 + index as u8),
            output_port_digest: digest(90 + index as u8),
            termination_port_digest: digest(100 + index as u8),
            compatibility_digest: digest(110 + index as u8),
        })
        .collect();
    CellSplitV1 {
        split_id: id("split.automation"),
        proposer_id: id("proposer"),
        evaluator_id: id("evaluator"),
        parent_cell_id: id("cell.parent"),
        organ_id: id("organ.retrieval"),
        parent_scope_digest: digest(/*seed*/ 1),
        predecessor_generation: Generation::new(/*value*/ 7).expect("generation"),
        successor_generation: Generation::new(/*value*/ 8).expect("generation"),
        parent_definition_digest: digest(/*seed*/ 2),
        parent_bundle_digest: digest(/*seed*/ 3),
        children,
        inheritance: CellBundleInheritanceV1 {
            base_mode: CellBundleModeV1::SharedImmutable,
            organ_adapter_mode: CellBundleModeV1::SharedImmutable,
            cell_adapter_mode: CellBundleModeV1::CloneMutable,
            head_mode: CellBundleModeV1::CloneMutable,
            compatibility_digest: digest(/*seed*/ 4),
            children: bundles,
        },
        state: CellStateSplitPlanV1 {
            recurrent: transform(/*seed*/ 120, CellStateTransformKindV1::Partition),
            eligibility: transform(/*seed*/ 123, CellStateTransformKindV1::Partition),
            optimizer: transform(/*seed*/ 126, CellStateTransformKindV1::Reset),
            cache_policy: CellCachePolicyV1::Revalidate,
            in_flight_policy: codex_hepta_types::CellInFlightPolicyV1::Drain,
            state_evidence_digest: digest(/*seed*/ 129),
        },
        ports: CellPortCompatibilityV1 {
            parent_input_port_digest: digest(/*seed*/ 130),
            parent_output_port_digest: digest(/*seed*/ 131),
            circuit_route_digest: digest(/*seed*/ 132),
            abi_digest: digest(/*seed*/ 133),
            children: ports,
        },
        resources: CellResourceDeltaV1 {
            inference_latency_micros: 100,
            training_steps: 200,
            communication_bytes: 300,
            migration_bytes: 400,
            evaluation_steps: 500,
            resident_bytes: 600,
            checkpoint_bytes: 700,
        },
        retirement: CellParentRetirementPlanV1 {
            disposition: CellParentDispositionV1::Retire,
            drain_watermark_digest: digest(/*seed*/ 134),
            tombstone_digest: digest(/*seed*/ 135),
            deletion_lineage_digest: digest(/*seed*/ 136),
            rollback_digest: digest(/*seed*/ 137),
        },
        evaluation: CellSplitEvaluationBindingV1 {
            no_change_baseline_id: id("baseline.no-change"),
            evaluation_id: id("evaluation.automation"),
            evaluator_id: id("evaluator"),
            evaluation_receipt_digest: digest(/*seed*/ 138),
            retention_receipt_digest: digest(/*seed*/ 139),
            negative_transfer_receipt_digest: digest(/*seed*/ 140),
            cost_receipt_digest: digest(/*seed*/ 141),
        },
        rollback_predecessor_digest: digest(/*seed*/ 142),
        evidence_digest: digest(/*seed*/ 143),
    }
}

struct Executor {
    evaluate_disposition: CellSplitEvaluationDispositionV1,
    canary_failures: u64,
    retired: bool,
}

impl Default for Executor {
    fn default() -> Self {
        Self {
            evaluate_disposition: CellSplitEvaluationDispositionV1::InsufficientEvidence,
            canary_failures: 0,
            retired: false,
        }
    }
}

impl CellSplitAutomationExecutorV1 for Executor {
    type Error = &'static str;

    fn evaluate(
        &mut self,
        split: &CellSplitV1,
    ) -> Result<CellSplitLongHorizonEvaluationReceiptV1, Self::Error> {
        Ok(crate::cell_split_evaluation::test_receipt_for_lifecycle(
            split,
            self.evaluate_disposition,
        ))
    }

    fn canary(&mut self, split: &CellSplitV1) -> Result<CellSplitCanaryReceiptV1, Self::Error> {
        Ok(
            CellSplitCanaryReceiptV1::new(CellSplitCanaryReceiptInputV1 {
                split_id: split.split_id.clone(),
                candidate_generation: split.successor_generation,
                dispatch_receipt_digest: digest(/*seed*/ 31),
                old_route_fence_digest: digest(/*seed*/ 32),
                child_route_digest: digest(/*seed*/ 33),
                observed_requests: 10,
                failed_requests: self.canary_failures,
                rollback_verified: true,
            })
            .expect("canary"),
        )
    }

    fn retire(&mut self, split: &CellSplitV1) -> Result<Digest32, Self::Error> {
        self.retired = true;
        Ok(split.retirement.tombstone_digest)
    }
}

fn proposal(split: &CellSplitV1) -> CellSplitProposalReceiptV1 {
    let signal = CellSplitProposalSignalV1::new(CellSplitProposalSignalInputV1 {
        parent_cell_id: split.parent_cell_id.clone(),
        parent_generation: split.predecessor_generation,
        parent_bundle_digest: split.parent_bundle_digest,
        trigger: CellSplitProposalTriggerV1::TaskCoverageOpportunity,
        trigger_evidence_digest: digest(/*seed*/ 41),
        policy_digest: digest(/*seed*/ 42),
        observation_sequence: 1,
        observed_at_micros: 10,
    })
    .expect("signal");
    CellSplitProposalSourceV1
        .emit(split, &signal)
        .expect("proposal")
}

struct TaskFlowFixture {
    _temp: tempfile::TempDir,
    layout: codex_hepta_paths::HeptaAgentLayout,
}

impl TaskFlowFixture {
    fn new() -> Self {
        let temp = tempfile::tempdir().expect("temp root");
        let root = temp.path().canonicalize().expect("canonical temp root");
        let fleet_root = HeptaFleetRoot::parse(root.join("fleet")).expect("fleet root");
        let registry = FleetRegistry::initialize(fleet_root.clone()).expect("fleet registry");
        let workspace = root.join("workspace");
        std::fs::create_dir(&workspace).expect("workspace");
        let workspace = workspace.canonicalize().expect("canonical workspace");
        let agent_id = AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12").expect("agent id");
        let manifest = AgentManifest::new(
            agent_id,
            WorkspaceBinding::new(workspace, &fleet_root).expect("binding"),
            ResourceBudget::local_default(),
        )
        .expect("manifest");
        Self {
            _temp: temp,
            layout: registry.register(manifest).expect("register").layout,
        }
    }
}

fn taskflow_fence(generation: u64) -> TaskFlowFence {
    TaskFlowFence::new(
        AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12").expect("agent id"),
        "cell-split-owner",
        /*owner_epoch*/ 1,
        generation,
        format!("cell-split-fence-{generation}"),
    )
    .expect("fence")
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn taskflow_owner_reopens_idempotently_and_rejects_stale_generation() {
    let fixture = TaskFlowFixture::new();
    let store = AutomationStore::open(&fixture.layout).await.expect("store");
    let split = split();
    let mut journal = CellSplitLifecycleJournalV1::proposed(&split).expect("journal");
    journal
        .record_proposal(digest(/*seed*/ 150))
        .expect("proposal event");

    let owner = CellSplitTaskFlowJournalOwnerV1::new(
        store.clone(),
        taskflow_fence(/*generation*/ 1),
        /*lease_duration_ms*/ 1,
    )
    .expect("owner");
    owner
        .commit_async(&journal, /*now_ms*/ 10)
        .await
        .expect("commit");
    assert_eq!(
        owner.load_async(&split.split_id).await.expect("load"),
        Some(journal.clone())
    );
    owner
        .commit_async(&journal, /*now_ms*/ 10)
        .await
        .expect("idempotent replay");

    let stale = CellSplitTaskFlowJournalOwnerV1::new(
        store,
        taskflow_fence(/*generation*/ 1),
        /*lease_duration_ms*/ 1,
    )
    .expect("stale owner");
    let mut next = journal.clone();
    next.quarantine(digest(/*seed*/ 151)).expect("next event");
    assert!(matches!(
        stale.commit_async(&next, /*now_ms*/ 20).await,
        Err(CellSplitAutomationErrorV1::TaskFlow(_))
    ));
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn taskflow_owner_replays_complete_retire_chain_in_one_fenced_commit() {
    let fixture = TaskFlowFixture::new();
    let store = AutomationStore::open(&fixture.layout).await.expect("store");
    let split = split();
    let owner = CellSplitTaskFlowJournalOwnerV1::new(
        store.clone(),
        taskflow_fence(/*generation*/ 1),
        /*lease_duration_ms*/ 1,
    )
    .expect("owner");
    let mut journal = CellSplitLifecycleJournalV1::proposed(&split).expect("journal");
    journal
        .record_proposal(digest(/*seed*/ 150))
        .expect("proposal");
    let evaluation = crate::cell_split_evaluation::test_receipt_for_lifecycle(
        &split,
        CellSplitEvaluationDispositionV1::EligibleForCanary,
    );
    journal
        .apply_evaluation(&split, &evaluation)
        .expect("evaluation");
    journal
        .begin_canary(evaluation.binding().evaluation_receipt_digest)
        .expect("canary start");
    let canary = CellSplitCanaryReceiptV1::new(CellSplitCanaryReceiptInputV1 {
        split_id: split.split_id.clone(),
        candidate_generation: split.successor_generation,
        dispatch_receipt_digest: digest(/*seed*/ 151),
        old_route_fence_digest: digest(/*seed*/ 152),
        child_route_digest: digest(/*seed*/ 153),
        observed_requests: 10,
        failed_requests: 0,
        rollback_verified: true,
    })
    .expect("canary receipt");
    journal.finish_canary(&canary).expect("canary finish");
    journal.retire(&split).expect("retire");

    // A single commit must advance each predecessor state in order. This
    // is the crash boundary used by a producer that batches its journal
    // before the first TaskFlow command is acknowledged.
    owner
        .commit_async(&journal, /*now_ms*/ 10)
        .await
        .expect("commit chain");
    assert_eq!(
        owner.load_async(&split.split_id).await.expect("load"),
        Some(journal.clone())
    );

    // A fresh owner can replay the terminal state without re-entering any
    // provider callback. A higher generation models lease takeover after
    // process restart; the external host still has to supply the lease.
    let reopened = CellSplitTaskFlowJournalOwnerV1::new(
        store,
        taskflow_fence(/*generation*/ 2),
        /*lease_duration_ms*/ 1,
    )
    .expect("reopened owner");
    assert_eq!(
        reopened.load_async(&split.split_id).await.expect("replay"),
        Some(journal)
    );
}

#[test]
fn proposal_source_is_deterministic_and_binds_parent_observation() {
    let split = split();
    let first = proposal(&split);
    let second = proposal(&split);
    assert_eq!(first, second);

    let bad_signal = CellSplitProposalSignalV1::new(CellSplitProposalSignalInputV1 {
        parent_cell_id: id("other-parent"),
        parent_generation: split.predecessor_generation,
        parent_bundle_digest: split.parent_bundle_digest,
        trigger: CellSplitProposalTriggerV1::ResourcePressure,
        trigger_evidence_digest: digest(/*seed*/ 41),
        policy_digest: digest(/*seed*/ 42),
        observation_sequence: 1,
        observed_at_micros: 10,
    })
    .expect("signal");
    assert_eq!(
        CellSplitProposalSourceV1.emit(&split, &bad_signal),
        Err(CellSplitAutomationErrorV1::Binding("parent observation"))
    );
}

#[test]
fn automation_rejects_wrong_retirement_tombstone_receipt() {
    let split = split();
    let receipt = proposal(&split);
    let mut owner = CellSplitInMemoryJournalOwnerV1::default();
    struct WrongRetirement;
    impl CellSplitAutomationExecutorV1 for WrongRetirement {
        type Error = &'static str;
        fn evaluate(
            &mut self,
            split: &CellSplitV1,
        ) -> Result<CellSplitLongHorizonEvaluationReceiptV1, Self::Error> {
            Executor {
                evaluate_disposition: CellSplitEvaluationDispositionV1::EligibleForCanary,
                ..Executor::default()
            }
            .evaluate(split)
        }
        fn canary(&mut self, split: &CellSplitV1) -> Result<CellSplitCanaryReceiptV1, Self::Error> {
            Executor::default().canary(split)
        }
        fn retire(&mut self, _split: &CellSplitV1) -> Result<Digest32, Self::Error> {
            Ok(digest(/*seed*/ 34))
        }
    }
    assert!(matches!(
        run_cell_split_automation_v1(&split, &receipt, &mut owner, &mut WrongRetirement),
        Err(CellSplitAutomationErrorV1::Binding(
            "retirement tombstone receipt"
        ))
    ));
    let journal = owner.load(&split.split_id).expect("load").expect("journal");
    assert_eq!(journal.current_state, CellSplitLifecycleStateV1::Retained);
}

#[test]
fn retirement_failure_cannot_mint_a_rollback_receipt() {
    struct FailedRetirement;
    impl CellSplitAutomationExecutorV1 for FailedRetirement {
        type Error = &'static str;

        fn evaluate(
            &mut self,
            split: &CellSplitV1,
        ) -> Result<CellSplitLongHorizonEvaluationReceiptV1, Self::Error> {
            Ok(crate::cell_split_evaluation::test_receipt_for_lifecycle(
                split,
                CellSplitEvaluationDispositionV1::EligibleForCanary,
            ))
        }

        fn canary(&mut self, split: &CellSplitV1) -> Result<CellSplitCanaryReceiptV1, Self::Error> {
            Executor::default().canary(split)
        }

        fn retire(&mut self, _split: &CellSplitV1) -> Result<Digest32, Self::Error> {
            Err("provider outcome unknown")
        }
    }

    let split = split();
    let receipt = proposal(&split);
    let mut owner = CellSplitInMemoryJournalOwnerV1::default();
    assert!(matches!(
        run_cell_split_automation_v1(&split, &receipt, &mut owner, &mut FailedRetirement),
        Err(CellSplitAutomationErrorV1::Executor(message))
            if message.contains("provider outcome unknown")
    ));
    let journal = owner.load(&split.split_id).expect("load").expect("journal");
    assert_eq!(journal.current_state, CellSplitLifecycleStateV1::Retained);
    assert_eq!(journal.events.len(), 4);
}

#[test]
fn reopened_retirement_reconciles_only_a_real_matching_tombstone() {
    struct ReconcileOnly {
        observed: Option<Digest32>,
    }
    impl CellSplitAutomationExecutorV1 for ReconcileOnly {
        type Error = &'static str;

        fn evaluate(
            &mut self,
            _split: &CellSplitV1,
        ) -> Result<CellSplitLongHorizonEvaluationReceiptV1, Self::Error> {
            panic!("reopened retirement must not reevaluate")
        }

        fn canary(
            &mut self,
            _split: &CellSplitV1,
        ) -> Result<CellSplitCanaryReceiptV1, Self::Error> {
            panic!("reopened retirement must not rerun canary")
        }

        fn retire(&mut self, _split: &CellSplitV1) -> Result<Digest32, Self::Error> {
            panic!("reopened retirement must not reissue effect")
        }

        fn observe_retirement(
            &mut self,
            _split: &CellSplitV1,
        ) -> Result<Option<Digest32>, Self::Error> {
            Ok(self.observed)
        }
    }

    let split = split();
    let proposal = proposal(&split);
    let mut owner = CellSplitInMemoryJournalOwnerV1::default();
    // Simulate an unknown result after a successful canary, leaving only
    // the durable Retained frontier as recoverable evidence.
    let mut failed = Executor::default();
    failed.evaluate_disposition = CellSplitEvaluationDispositionV1::EligibleForCanary;
    let mut journal = CellSplitLifecycleJournalV1::proposed(&split).unwrap();
    journal.record_proposal(proposal.proposal_digest).unwrap();
    let evaluation = failed.evaluate(&split).unwrap();
    journal.apply_evaluation(&split, &evaluation).unwrap();
    journal
        .begin_canary(evaluation.binding().evaluation_receipt_digest)
        .unwrap();
    journal
        .finish_canary(&failed.canary(&split).unwrap())
        .unwrap();
    owner.commit(&journal).unwrap();

    let unchanged = run_cell_split_automation_v1(
        &split,
        &proposal,
        &mut owner,
        &mut ReconcileOnly { observed: None },
    )
    .unwrap();
    assert_eq!(unchanged.state, CellSplitLifecycleStateV1::Retained);

    assert!(matches!(
        run_cell_split_automation_v1(
            &split,
            &proposal,
            &mut owner,
            &mut ReconcileOnly {
                observed: Some(digest(/*seed*/ 34))
            },
        ),
        Err(CellSplitAutomationErrorV1::Binding(
            "reopened retirement tombstone receipt"
        ))
    ));
    let recovered = run_cell_split_automation_v1(
        &split,
        &proposal,
        &mut owner,
        &mut ReconcileOnly {
            observed: Some(split.retirement.tombstone_digest),
        },
    )
    .unwrap();
    assert_eq!(recovered.state, CellSplitLifecycleStateV1::Retired);
    assert_eq!(
        owner.load(&split.split_id).unwrap().unwrap().events.len(),
        5
    );
}

#[test]
fn automation_runs_proposal_evaluation_canary_retain_and_retire() {
    let split = split();
    let receipt = proposal(&split);
    let mut owner = CellSplitInMemoryJournalOwnerV1::default();
    let mut executor = Executor {
        evaluate_disposition: CellSplitEvaluationDispositionV1::EligibleForCanary,
        ..Executor::default()
    };
    let outcome = run_cell_split_automation_v1(&split, &receipt, &mut owner, &mut executor)
        .expect("automation");
    assert_eq!(outcome.state, CellSplitLifecycleStateV1::Retired);
    assert!(executor.retired);
    let journal = owner.load(&split.split_id).expect("load").expect("journal");
    assert_eq!(journal.events.len(), 5);
    assert_eq!(journal.current_state, CellSplitLifecycleStateV1::Retired);

    let replayed = run_cell_split_automation_v1(&split, &receipt, &mut owner, &mut executor)
        .expect("terminal replay");
    assert_eq!(replayed.state, CellSplitLifecycleStateV1::Retired);
}

#[test]
fn automation_quarantines_failed_canary_and_never_retires() {
    let split = split();
    let receipt = proposal(&split);
    let mut owner = CellSplitInMemoryJournalOwnerV1::default();
    let mut executor = Executor {
        evaluate_disposition: CellSplitEvaluationDispositionV1::EligibleForCanary,
        canary_failures: 10,
        ..Executor::default()
    };
    let outcome = run_cell_split_automation_v1(&split, &receipt, &mut owner, &mut executor)
        .expect("automation");
    assert_eq!(outcome.state, CellSplitLifecycleStateV1::Quarantined);
    assert!(!executor.retired);
}

#[test]
fn learning_ledger_replays_complete_retire_chain_after_restart() {
    let directory = tempfile::tempdir().expect("temporary directory");
    let ledger_path = directory.path().join("ledger");
    let witness_path = directory.path().join("witness");
    let split = split();
    let binding = digest(/*seed*/ 170);
    let mut owner = CellSplitLearningLedgerJournalOwnerV1::create(
        std::fs::File::create(&ledger_path).expect("ledger"),
        std::fs::File::create(&witness_path).expect("witness"),
        binding,
        /*max_records*/ 32,
    )
    .expect("owner");
    let proposal = proposal(&split);
    let mut executor = Executor {
        evaluate_disposition: CellSplitEvaluationDispositionV1::EligibleForCanary,
        ..Executor::default()
    };
    let outcome = run_cell_split_automation_v1(&split, &proposal, &mut owner, &mut executor)
        .expect("durable automation");
    assert_eq!(outcome.state, CellSplitLifecycleStateV1::Retired);
    let committed = owner.load(&split.split_id).expect("load").expect("journal");
    assert_eq!(committed.events.len(), 5);
    drop(owner);

    let reopened = CellSplitLearningLedgerJournalOwnerV1::recover(
        std::fs::OpenOptions::new()
            .read(true)
            .write(true)
            .open(&ledger_path)
            .expect("reopen ledger"),
        std::fs::OpenOptions::new()
            .read(true)
            .write(true)
            .open(&witness_path)
            .expect("reopen witness"),
        binding,
        /*max_records*/ 32,
    )
    .expect("reopen owner");
    assert_eq!(
        reopened.load(&split.split_id).expect("replay"),
        Some(committed)
    );
}

#[test]
fn learning_ledger_replays_retained_to_rollback_chain() {
    let directory = tempfile::tempdir().expect("temporary directory");
    let ledger_path = directory.path().join("ledger");
    let witness_path = directory.path().join("witness");
    let split = split();
    let binding = digest(/*seed*/ 171);
    let mut owner = CellSplitLearningLedgerJournalOwnerV1::create(
        std::fs::File::create(&ledger_path).expect("ledger"),
        std::fs::File::create(&witness_path).expect("witness"),
        binding,
        /*max_records*/ 32,
    )
    .expect("owner");
    let proposal = proposal(&split);
    let mut journal = CellSplitLifecycleJournalV1::proposed(&split).expect("journal");
    journal
        .record_proposal(proposal.proposal_digest)
        .expect("proposal");
    let evaluation = crate::cell_split_evaluation::test_receipt_for_lifecycle(
        &split,
        CellSplitEvaluationDispositionV1::EligibleForCanary,
    );
    journal
        .apply_evaluation(&split, &evaluation)
        .expect("evaluation");
    journal
        .begin_canary(evaluation.binding().evaluation_receipt_digest)
        .expect("canary start");
    let canary = CellSplitCanaryReceiptV1::new(CellSplitCanaryReceiptInputV1 {
        split_id: split.split_id.clone(),
        candidate_generation: split.successor_generation,
        dispatch_receipt_digest: digest(/*seed*/ 172),
        old_route_fence_digest: digest(/*seed*/ 173),
        child_route_digest: digest(/*seed*/ 174),
        observed_requests: 10,
        failed_requests: 0,
        rollback_verified: true,
    })
    .expect("canary");
    journal.finish_canary(&canary).expect("retained");
    journal
        .rollback(&split, digest(/*seed*/ 175))
        .expect("rollback");
    owner.commit(&journal).expect("durable rollback");
    drop(owner);

    let reopened = CellSplitLearningLedgerJournalOwnerV1::recover(
        std::fs::OpenOptions::new()
            .read(true)
            .write(true)
            .open(&ledger_path)
            .expect("reopen ledger"),
        std::fs::OpenOptions::new()
            .read(true)
            .write(true)
            .open(&witness_path)
            .expect("reopen witness"),
        binding,
        /*max_records*/ 32,
    )
    .expect("reopen owner");
    let replayed = reopened
        .load(&split.split_id)
        .expect("replay")
        .expect("journal");
    assert_eq!(
        replayed.current_state,
        CellSplitLifecycleStateV1::RolledBack
    );
    assert_eq!(replayed.events.len(), 5);
}

#[test]
fn pending_canary_reconciles_from_original_owner_without_replaying_any_effect() {
    struct ReadOnlyCanary {
        observed: Option<CellSplitCanaryReceiptV1>,
    }
    impl CellSplitAutomationExecutorV1 for ReadOnlyCanary {
        type Error = &'static str;

        fn evaluate(
            &mut self,
            _split: &CellSplitV1,
        ) -> Result<CellSplitLongHorizonEvaluationReceiptV1, Self::Error> {
            panic!("reopened canary must not reevaluate")
        }
        fn canary(
            &mut self,
            _split: &CellSplitV1,
        ) -> Result<CellSplitCanaryReceiptV1, Self::Error> {
            panic!("reopened canary must not redispatch")
        }
        fn observe_canary(
            &mut self,
            _split: &CellSplitV1,
            _evaluation_receipt_digest: Digest32,
        ) -> Result<Option<CellSplitCanaryReceiptV1>, Self::Error> {
            Ok(self.observed.clone())
        }
        fn retire(&mut self, split: &CellSplitV1) -> Result<Digest32, Self::Error> {
            Ok(split.retirement.tombstone_digest)
        }
    }
    let split = split();
    let proposal = proposal(&split);
    let mut owner = CellSplitInMemoryJournalOwnerV1::default();
    let mut journal = CellSplitLifecycleJournalV1::proposed(&split).unwrap();
    journal.record_proposal(proposal.proposal_digest).unwrap();
    let evaluation = crate::cell_split_evaluation::test_receipt_for_lifecycle(
        &split,
        CellSplitEvaluationDispositionV1::EligibleForCanary,
    );
    journal.apply_evaluation(&split, &evaluation).unwrap();
    journal
        .begin_canary(evaluation.binding().evaluation_receipt_digest)
        .unwrap();
    owner.commit(&journal).unwrap();

    assert!(matches!(
        run_cell_split_automation_v1(
            &split,
            &proposal,
            &mut owner,
            &mut ReadOnlyCanary { observed: None },
        ),
        Err(CellSplitAutomationErrorV1::Binding(
            "pending canary requires owner reconciliation"
        ))
    ));
    assert_eq!(
        owner.load(&split.split_id).unwrap().unwrap().current_state,
        CellSplitLifecycleStateV1::CanaryRunning
    );
    let canary = Executor::default().canary(&split).unwrap();
    assert_eq!(
        run_cell_split_automation_v1(
            &split,
            &proposal,
            &mut owner,
            &mut ReadOnlyCanary {
                observed: Some(canary)
            },
        )
        .unwrap()
        .state,
        CellSplitLifecycleStateV1::Retired
    );
}

#[test]
fn accepted_evaluation_restarts_from_durable_receipt_without_reevaluation() {
    struct AcceptedOnly;
    impl CellSplitAutomationExecutorV1 for AcceptedOnly {
        type Error = &'static str;
        fn evaluate(
            &mut self,
            _split: &CellSplitV1,
        ) -> Result<CellSplitLongHorizonEvaluationReceiptV1, Self::Error> {
            panic!("accepted evaluation is durable")
        }
        fn canary(&mut self, split: &CellSplitV1) -> Result<CellSplitCanaryReceiptV1, Self::Error> {
            Executor::default().canary(split)
        }
        fn retire(&mut self, split: &CellSplitV1) -> Result<Digest32, Self::Error> {
            Ok(split.retirement.tombstone_digest)
        }
    }
    let split = split();
    let proposal = proposal(&split);
    let mut journal = CellSplitLifecycleJournalV1::proposed(&split).unwrap();
    journal.record_proposal(proposal.proposal_digest).unwrap();
    let evaluation = crate::cell_split_evaluation::test_receipt_for_lifecycle(
        &split,
        CellSplitEvaluationDispositionV1::EligibleForCanary,
    );
    journal.apply_evaluation(&split, &evaluation).unwrap();
    let mut owner = CellSplitInMemoryJournalOwnerV1::default();
    owner.commit(&journal).unwrap();
    assert_eq!(
        run_cell_split_automation_v1(&split, &proposal, &mut owner, &mut AcceptedOnly)
            .unwrap()
            .state,
        CellSplitLifecycleStateV1::Retired
    );
}

#[test]
fn ambiguous_canary_keeps_pending_frontier_instead_of_fabricating_quarantine() {
    struct UnknownCanary;
    impl CellSplitAutomationExecutorV1 for UnknownCanary {
        type Error = &'static str;
        fn evaluate(
            &mut self,
            split: &CellSplitV1,
        ) -> Result<CellSplitLongHorizonEvaluationReceiptV1, Self::Error> {
            Ok(crate::cell_split_evaluation::test_receipt_for_lifecycle(
                split,
                CellSplitEvaluationDispositionV1::EligibleForCanary,
            ))
        }
        fn canary(
            &mut self,
            _split: &CellSplitV1,
        ) -> Result<CellSplitCanaryReceiptV1, Self::Error> {
            Err("ACK lost")
        }
        fn retire(&mut self, _split: &CellSplitV1) -> Result<Digest32, Self::Error> {
            panic!("must not retire without canary receipt")
        }
    }
    let split = split();
    let proposal = proposal(&split);
    let mut owner = CellSplitInMemoryJournalOwnerV1::default();
    assert!(matches!(
        run_cell_split_automation_v1(&split, &proposal, &mut owner, &mut UnknownCanary),
        Err(CellSplitAutomationErrorV1::Executor(message))
            if message.contains("requires reconciliation")
    ));
    assert_eq!(
        owner.load(&split.split_id).unwrap().unwrap().current_state,
        CellSplitLifecycleStateV1::CanaryRunning
    );
}

#[path = "cell_split_taskflow_tests.rs"]
mod taskflow_regressions;
