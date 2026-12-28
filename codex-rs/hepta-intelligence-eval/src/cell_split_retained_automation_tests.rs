use super::*;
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
use pretty_assertions::assert_eq;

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
            child_generation: Generation::new(8).expect("generation"),
            child_scope_digest: digest(10),
            lineage_digest: digest(17),
            child_definition_digest: digest(11),
            child_bundle_digest: digest(12),
            dataset_partition_digest: digest(13),
            task_objective_digest: digest(14),
            route_predicate_digest: digest(15),
            fallback_route_digest: digest(16),
            route_mode: CellRouteModeV1::Exclusive,
        },
        CellChildV1 {
            child_cell_id: id("cell.b"),
            child_generation: Generation::new(8).expect("generation"),
            child_scope_digest: digest(20),
            lineage_digest: digest(27),
            child_definition_digest: digest(21),
            child_bundle_digest: digest(22),
            dataset_partition_digest: digest(23),
            task_objective_digest: digest(24),
            route_predicate_digest: digest(25),
            fallback_route_digest: digest(26),
            route_mode: CellRouteModeV1::Exclusive,
        },
    ];
    let bundles = children
        .iter()
        .enumerate()
        .map(|(index, child)| CellBundleBindingV1 {
            child_cell_id: child.child_cell_id.clone(),
            base_digest: digest(30),
            organ_adapter_digest: digest(40),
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
        parent_scope_digest: digest(1),
        predecessor_generation: Generation::new(7).expect("generation"),
        successor_generation: Generation::new(8).expect("generation"),
        parent_definition_digest: digest(2),
        parent_bundle_digest: digest(3),
        children,
        inheritance: CellBundleInheritanceV1 {
            base_mode: CellBundleModeV1::SharedImmutable,
            organ_adapter_mode: CellBundleModeV1::SharedImmutable,
            cell_adapter_mode: CellBundleModeV1::CloneMutable,
            head_mode: CellBundleModeV1::CloneMutable,
            compatibility_digest: digest(4),
            children: bundles,
        },
        state: CellStateSplitPlanV1 {
            recurrent: transform(120, CellStateTransformKindV1::Partition),
            eligibility: transform(123, CellStateTransformKindV1::Partition),
            optimizer: transform(126, CellStateTransformKindV1::Reset),
            cache_policy: CellCachePolicyV1::Revalidate,
            in_flight_policy: codex_hepta_types::CellInFlightPolicyV1::Drain,
            state_evidence_digest: digest(129),
        },
        ports: CellPortCompatibilityV1 {
            parent_input_port_digest: digest(130),
            parent_output_port_digest: digest(131),
            circuit_route_digest: digest(132),
            abi_digest: digest(133),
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
            drain_watermark_digest: digest(134),
            tombstone_digest: digest(135),
            deletion_lineage_digest: digest(136),
            rollback_digest: digest(137),
        },
        evaluation: CellSplitEvaluationBindingV1 {
            no_change_baseline_id: id("baseline.no-change"),
            evaluation_id: id("evaluation.automation"),
            evaluator_id: id("evaluator"),
            evaluation_receipt_digest: digest(138),
            retention_receipt_digest: digest(139),
            negative_transfer_receipt_digest: digest(140),
            cost_receipt_digest: digest(141),
        },
        rollback_predecessor_digest: digest(142),
        evidence_digest: digest(143),
    }
}

struct Executor {
    observation_owner_id: StableId,
    evaluate_disposition: CellSplitEvaluationDispositionV1,
    canary_failures: u64,
    retired: bool,
}

impl Default for Executor {
    fn default() -> Self {
        Self {
            observation_owner_id: id("fixture.owner"),
            evaluate_disposition: CellSplitEvaluationDispositionV1::InsufficientEvidence,
            canary_failures: 0,
            retired: false,
        }
    }
}

fn completion_fixture<T>(
    request: &CellSplitEffectRequestV1,
    value: T,
) -> CellSplitOwnerCompletionV1<T> {
    CellSplitOwnerCompletionV1 {
        request: request.clone(),
        owner_id: request.observation_owner_id.clone(),
        record_id: id(&format!("fixture.record.{}", request.content_digest())),
        record_digest: request.content_digest(),
        value,
    }
}

fn completed_fixture<T>(
    request: &CellSplitEffectRequestV1,
    value: T,
) -> CellSplitEffectObservationV1<T> {
    CellSplitEffectObservationV1::Completed(completion_fixture(request, value))
}

impl CellSplitAutomationExecutorV1 for Executor {
    type Error = &'static str;

    fn observation_owner_id(&self) -> &StableId {
        &self.observation_owner_id
    }

    fn observe_evaluation(
        &mut self,
        request: &CellSplitEffectRequestV1,
        split: &CellSplitV1,
    ) -> Result<CellSplitEffectObservationV1<CellSplitLongHorizonEvaluationReceiptV1>, Self::Error>
    {
        Ok(completed_fixture(
            request,
            crate::cell_split_evaluation::test_receipt_for_lifecycle(
                split,
                self.evaluate_disposition,
            ),
        ))
    }

    fn observe_canary(
        &mut self,
        request: &CellSplitEffectRequestV1,
        split: &CellSplitV1,
    ) -> Result<CellSplitEffectObservationV1<CellSplitCanaryReceiptV1>, Self::Error> {
        let receipt = CellSplitCanaryReceiptV1::new(
            split.split_id.clone(),
            split.successor_generation,
            digest(/* seed */ 31),
            digest(/* seed */ 32),
            digest(/* seed */ 33),
            /* observed_requests */ 10,
            self.canary_failures,
            /* rollback_verified */ true,
        )
        .expect("canary");
        Ok(completed_fixture(request, receipt))
    }

    fn observe_retirement(
        &mut self,
        request: &CellSplitEffectRequestV1,
        split: &CellSplitV1,
    ) -> Result<CellSplitEffectObservationV1<CellSplitRetirementReceiptV1>, Self::Error> {
        // Fixture observation only; no drain, deletion, model, or provider call.
        self.retired = true;
        Ok(completed_fixture(
            request,
            CellSplitRetirementReceiptV1 {
                parent_cell_id: split.parent_cell_id.clone(),
                predecessor_generation: split.predecessor_generation,
                parent_scope_digest: split.parent_scope_digest,
                drain_watermark_digest: split.retirement.drain_watermark_digest,
                tombstone_digest: split.retirement.tombstone_digest,
                deletion_lineage_digest: split.retirement.deletion_lineage_digest,
                rollback_digest: split.retirement.rollback_digest,
            },
        ))
    }
}

fn proposal(split: &CellSplitV1) -> CellSplitProposalReceiptV1 {
    let signal = CellSplitProposalSignalV1::new(
        split.parent_cell_id.clone(),
        split.predecessor_generation,
        split.parent_bundle_digest,
        CellSplitProposalTriggerV1::TaskCoverageOpportunity,
        digest(41),
        digest(42),
        1,
        10,
    )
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
        1,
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
        .record_proposal(digest(150))
        .expect("proposal event");

    let owner =
        CellSplitTaskFlowJournalOwnerV1::new(store.clone(), taskflow_fence(1), 1).expect("owner");
    owner.commit_async(&journal, 10).await.expect("commit");
    assert_eq!(
        owner.load_async(&split.split_id).await.expect("load"),
        Some(journal.clone())
    );
    owner
        .commit_async(&journal, 10)
        .await
        .expect("idempotent replay");

    let stale =
        CellSplitTaskFlowJournalOwnerV1::new(store, taskflow_fence(1), 1).expect("stale owner");
    let mut next = journal.clone();
    next.quarantine(digest(151)).expect("next event");
    assert!(matches!(
        stale.commit_async(&next, 20).await,
        Err(CellSplitAutomationErrorV1::TaskFlow(_))
    ));
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn taskflow_owner_replays_complete_retire_chain_in_one_fenced_commit() {
    let fixture = TaskFlowFixture::new();
    let store = AutomationStore::open(&fixture.layout).await.expect("store");
    let split = split();
    let owner =
        CellSplitTaskFlowJournalOwnerV1::new(store.clone(), taskflow_fence(1), 1).expect("owner");
    let mut journal = CellSplitLifecycleJournalV1::proposed(&split).expect("journal");
    journal.record_proposal(digest(150)).expect("proposal");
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
    let canary = CellSplitCanaryReceiptV1::new(
        split.split_id.clone(),
        split.successor_generation,
        digest(151),
        digest(152),
        digest(153),
        10,
        0,
        true,
    )
    .expect("canary receipt");
    journal.finish_canary(&canary).expect("canary finish");
    journal.retire(&split).expect("retire");

    // A single commit must advance each predecessor state in order. This
    // is the crash boundary used by a producer that batches its journal
    // before the first TaskFlow command is acknowledged.
    owner
        .commit_async(&journal, 10)
        .await
        .expect("commit chain");
    assert_eq!(
        owner.load_async(&split.split_id).await.expect("load"),
        Some(journal.clone())
    );

    // A fresh owner can replay the terminal state without re-entering any
    // provider callback. A higher generation models lease takeover after
    // process restart; the external host still has to supply the lease.
    let reopened =
        CellSplitTaskFlowJournalOwnerV1::new(store, taskflow_fence(2), 1).expect("reopened owner");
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

    let bad_signal = CellSplitProposalSignalV1::new(
        id("other-parent"),
        split.predecessor_generation,
        split.parent_bundle_digest,
        CellSplitProposalTriggerV1::ResourcePressure,
        digest(41),
        digest(42),
        1,
        10,
    )
    .expect("signal");
    assert_eq!(
        CellSplitProposalSourceV1.emit(&split, &bad_signal),
        Err(CellSplitAutomationErrorV1::Binding("parent observation"))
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
    let binding = digest(170);
    let mut owner = CellSplitLearningLedgerJournalOwnerV1::create(
        std::fs::File::create(&ledger_path).expect("ledger"),
        std::fs::File::create(&witness_path).expect("witness"),
        binding,
        32,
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
        32,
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
    let binding = digest(171);
    let mut owner = CellSplitLearningLedgerJournalOwnerV1::create(
        std::fs::File::create(&ledger_path).expect("ledger"),
        std::fs::File::create(&witness_path).expect("witness"),
        binding,
        32,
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
    let canary = CellSplitCanaryReceiptV1::new(
        split.split_id.clone(),
        split.successor_generation,
        digest(172),
        digest(173),
        digest(174),
        10,
        0,
        true,
    )
    .expect("canary");
    journal.finish_canary(&canary).expect("retained");
    journal.rollback(&split, digest(175)).expect("rollback");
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
        32,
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

// These fixtures observe pre-existing records only. They do not establish
// signed product evaluation, provider completion, or a production owner.
struct RecordedCompletionFixture {
    evaluation: CellSplitOwnerCompletionV1<CellSplitLongHorizonEvaluationReceiptV1>,
    canary: CellSplitOwnerCompletionV1<CellSplitCanaryReceiptV1>,
    retirement: CellSplitOwnerCompletionV1<CellSplitRetirementReceiptV1>,
    observations: [usize; 3],
}

impl CellSplitAutomationExecutorV1 for RecordedCompletionFixture {
    type Error = &'static str;

    fn observation_owner_id(&self) -> &StableId {
        &self.evaluation.owner_id
    }

    fn observe_evaluation(
        &mut self,
        request: &CellSplitEffectRequestV1,
        _split: &CellSplitV1,
    ) -> Result<CellSplitEffectObservationV1<CellSplitLongHorizonEvaluationReceiptV1>, Self::Error>
    {
        assert_eq!(request, &self.evaluation.request);
        self.observations[0] += 1;
        Ok(CellSplitEffectObservationV1::Completed(
            self.evaluation.clone(),
        ))
    }

    fn observe_canary(
        &mut self,
        request: &CellSplitEffectRequestV1,
        _split: &CellSplitV1,
    ) -> Result<CellSplitEffectObservationV1<CellSplitCanaryReceiptV1>, Self::Error> {
        assert_eq!(request, &self.canary.request);
        self.observations[1] += 1;
        Ok(CellSplitEffectObservationV1::Completed(self.canary.clone()))
    }

    fn observe_retirement(
        &mut self,
        request: &CellSplitEffectRequestV1,
        _split: &CellSplitV1,
    ) -> Result<CellSplitEffectObservationV1<CellSplitRetirementReceiptV1>, Self::Error> {
        assert_eq!(request, &self.retirement.request);
        self.observations[2] += 1;
        Ok(CellSplitEffectObservationV1::Completed(
            self.retirement.clone(),
        ))
    }
}

fn retained_observation_fixture(
    split: &CellSplitV1,
    proposal: &CellSplitProposalReceiptV1,
) -> (CellSplitLifecycleJournalV1, RecordedCompletionFixture) {
    let observation_owner_id = id("fixture.owner");
    let mut journal = CellSplitLifecycleJournalV1::proposed(split).expect("journal");
    journal
        .record_proposal(proposal.proposal_digest)
        .expect("proposal");
    let evaluation_request = phase_request(
        &observation_owner_id,
        split,
        proposal,
        &journal,
        CellSplitEffectPhaseV1::Evaluation,
    )
    .expect("evaluation request");
    let evaluation = crate::cell_split_evaluation::test_receipt_for_lifecycle(
        split,
        CellSplitEvaluationDispositionV1::EligibleForCanary,
    );
    journal
        .apply_evaluation(split, &evaluation)
        .expect("evaluation");
    let mut evaluated_split = split.clone();
    evaluation
        .bind_contract(&mut evaluated_split)
        .expect("fixture binding");
    journal
        .begin_canary(evaluation.binding().evaluation_receipt_digest)
        .expect("canary intent");
    let canary_request = phase_request(
        &observation_owner_id,
        &evaluated_split,
        proposal,
        &journal,
        CellSplitEffectPhaseV1::Canary,
    )
    .expect("canary request");
    let canary = CellSplitCanaryReceiptV1::new(
        split.split_id.clone(),
        split.successor_generation,
        digest(/* seed */ 181),
        digest(/* seed */ 182),
        digest(/* seed */ 183),
        /* observed_requests */ 10,
        /* failed_requests */ 0,
        /* rollback_verified */ true,
    )
    .expect("normal canary record");
    journal.finish_canary(&canary).expect("retained");
    let retirement_request = phase_request(
        &observation_owner_id,
        &evaluated_split,
        proposal,
        &journal,
        CellSplitEffectPhaseV1::Retirement,
    )
    .expect("retirement request");
    let retirement = CellSplitRetirementReceiptV1 {
        parent_cell_id: split.parent_cell_id.clone(),
        predecessor_generation: split.predecessor_generation,
        parent_scope_digest: split.parent_scope_digest,
        drain_watermark_digest: split.retirement.drain_watermark_digest,
        tombstone_digest: split.retirement.tombstone_digest,
        deletion_lineage_digest: split.retirement.deletion_lineage_digest,
        rollback_digest: split.retirement.rollback_digest,
    };
    (
        journal,
        RecordedCompletionFixture {
            evaluation: completion_fixture(&evaluation_request, evaluation),
            canary: completion_fixture(&canary_request, canary),
            retirement: completion_fixture(&retirement_request, retirement),
            observations: [0; 3],
        },
    )
}

#[test]
fn retained_observations_resume_retirement_and_reopen_idempotently() {
    let split = split();
    let proposal = proposal(&split);
    let (retained, mut observations) = retained_observation_fixture(&split, &proposal);
    let original_prefix = retained.events.clone();
    let expected_completion = observations.retirement.reference_digest();
    let mut owner = CellSplitInMemoryJournalOwnerV1::default();
    owner
        .commit(&retained)
        .expect("already durable retained phase");

    let completed = run_cell_split_automation_v1(&split, &proposal, &mut owner, &mut observations)
        .expect("observe and complete retirement");
    assert_eq!(completed.state, CellSplitLifecycleStateV1::Retired);
    assert_eq!(completed.awaiting_owner, None);
    assert_eq!(
        completed.retirement_completion_digest,
        Some(expected_completion)
    );
    let durable = owner.load(&split.split_id).expect("load").expect("journal");
    assert_eq!(&durable.events[..original_prefix.len()], &original_prefix);
    assert_eq!(durable.events.len(), original_prefix.len() + 1);

    let reopened = run_cell_split_automation_v1(&split, &proposal, &mut owner, &mut observations)
        .expect("recover the same typed records");
    assert_eq!(reopened, completed);
    assert_eq!(owner.load(&split.split_id).expect("reopen"), Some(durable));
    assert_eq!(observations.observations, [2; 3]);
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn recorded_terminal_resume_is_completed_under_the_existing_fence() {
    let fixture = TaskFlowFixture::new();
    let store = AutomationStore::open(&fixture.layout).await.expect("store");
    let split = split();
    let proposal = proposal(&split);
    let (mut journal, observations) = retained_observation_fixture(&split, &proposal);
    let owner = CellSplitTaskFlowJournalOwnerV1::new(
        store.clone(),
        taskflow_fence(/* generation */ 1),
        CellSplitTaskFlowJournalOwnerV1::DEFAULT_LEASE_DURATION_MS,
    )
    .expect("owner");
    owner
        .commit_async(&journal, /* now_ms */ 10)
        .await
        .expect("retained phase");
    journal
        .retire_with_completion_receipt(&split, observations.retirement.reference_digest())
        .expect("retirement record");
    let event = journal.events.last().expect("retirement event");
    let token = encode_lifecycle_event(event, None).expect("bounded token");
    let current = owner
        .snapshot(&split.split_id)
        .await
        .expect("snapshot")
        .expect("run");
    let wait_id = format!("{}:event:{}:wait", current.run.run_id, event.sequence);
    let waiting = owner
        .apply_bound_command(
            current,
            wait_id,
            TaskFlowTransition::Wait {
                token,
                resume_node: Some(lifecycle_node(event.to).to_string()),
            },
            /* now_ms */ 10,
            /* role_ledger */ None,
        )
        .await
        .expect("ordinary wait");
    let resumed = owner
        .ensure_run_ready(waiting, /* now_ms */ 10, /* role_ledger */ None)
        .await
        .expect("ordinary resume");
    assert_eq!(resumed.run.state, TaskFlowRunState::Running);
    assert_eq!(resumed.journal, journal);

    owner
        .commit_async(&journal, /* now_ms */ 10)
        .await
        .expect("complete recorded intent");
    let terminal = owner
        .snapshot(&split.split_id)
        .await
        .expect("snapshot")
        .expect("run");
    assert_eq!(terminal.run.state, TaskFlowRunState::Succeeded);
    assert_eq!(terminal.journal, journal);
    let event_count = terminal.event_count;
    owner
        .commit_async(&journal, /* now_ms */ 10)
        .await
        .expect("terminal replay");
    let reopened = owner
        .snapshot(&split.split_id)
        .await
        .expect("snapshot")
        .expect("run");
    assert_eq!(reopened.event_count, event_count);
    assert_eq!(reopened.run, terminal.run);
}

#[path = "cell_split_retained_pending_tests.rs"]
mod pending_observations;
