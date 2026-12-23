//! Actual file journal and canonical continuation integration. Model/scorer
//! fixtures are local; V3 qualification and deployment remain separate gates.
use super::*;
use crate::intelligence_cell::*;
use codex_hepta_intuition::*;
use codex_hepta_neuron::*;
use std::sync::Arc;
use std::sync::Mutex;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;

#[path = "intelligence_cell_test_support.rs"]
pub(super) mod support;
use support::*;

pub(super) fn live_record(value: &Fixture) -> codex_hepta_learning_ledger::RunStartRecordV1 {
    run_record(value, "agent.product")
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn committed_cell_changes_consumed_policy_and_cold_replay_does_not_dispatch() {
    let directory = tempfile::tempdir().expect("directory");
    let control = Arc::new(Mutex::new(ControlState::default()));
    let capture = Arc::new(Mutex::new(Vec::new()));
    let mut previous = None;
    let record = live_record(&fixture());
    for attempt in 0..2 {
        let value = fixture();
        if attempt == 1 {
            control.lock().expect("clock").now_micros = Some(2000);
        }
        let original = value.inputs.intuition_request.clone();
        assert!(matches!(
            decide_calibrated_v2(original.clone())
                .expect("old policy")
                .disposition,
            CalibratedDispositionV1::Selected(_)
        ));
        let authority = directory.path().join("authority.json");
        write_authority_file(
            &authority,
            &value.owners,
            value.request.snapshot.revocation_frontier_digest(),
        );
        let runner = AgentdIntelligenceProductRunnerV1::new(authority, authority_verifier())
            .expect("runner");
        let cell = stage(
            directory.path(),
            &value,
            /*observation*/ 1,
            Arc::clone(&control),
            Arc::clone(&capture),
        );
        let completed = runner
            .prepare_cell_for_run_start(
                &record,
                value.request,
                value.inputs,
                cell.scope().clone(),
                cell,
                /*selected_evaluation*/ None,
            )
            .await
            .expect("Cell continuation");
        assert!(matches!(
            completed.outcome,
            AgentdIntelligenceProductOutcomeV1::SlowPath
        ));
        let policy = completed.policy;
        assert!(
            canonical_runtime_commitment_payload_v2(
                &original,
                &policy.product.profile,
                &policy.product.scoring,
                &policy.product.assignment
            )
            .is_err()
        );
        let checkpoint = capture
            .lock()
            .expect("capture")
            .last()
            .expect("scored checkpoint")
            .clone();
        assert_eq!(
            policy.request.state_digest,
            checkpoint.receipt.checkpoint_after
        );
        let current = (
            policy.request,
            policy.product.scoring.feature_snapshot_digest,
            checkpoint,
        );
        if let Some(previous) = previous {
            assert_eq!(current, previous);
        }
        previous = Some(current);
    }
    let state = control.lock().expect("control");
    assert_eq!((state.executions, state.reads), (1, 0));
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn cell_rescores_same_candidate_through_real_context_and_signed_evaluation() {
    let (value, trust) = signed::signed_fixture();
    let original = value.inputs.intuition_request.clone();
    let directory = tempfile::tempdir().expect("directory");
    let authority = directory.path().join("authority.json");
    write_authority_file(
        &authority,
        &value.owners,
        value.request.snapshot.revocation_frontier_digest(),
    );
    let runner = AgentdIntelligenceProductRunnerV1::new(authority, authority_verifier())
        .expect("runner")
        .with_evaluation_trust(trust)
        .expect("independent evaluator trust");
    let record = live_record(&value);
    let capture = Arc::new(Mutex::new(Vec::new()));
    let cell = stage(
        directory.path(),
        &value,
        /*observation*/ 3,
        Arc::new(Mutex::new(ControlState::default())),
        Arc::clone(&capture),
    );
    let completed = runner
        .prepare_cell_for_run_start(
            &record,
            value.request,
            value.inputs,
            cell.scope().clone(),
            cell,
            /*selected_evaluation*/ None,
        )
        .await
        .expect("Cell then signed evaluation");
    assert!(matches!(
        completed.outcome,
        AgentdIntelligenceProductOutcomeV1::Ready(_)
    ));
    assert_ne!(completed.policy.request, original);
    let captured = capture.lock().expect("capture");
    let checkpoint = &captured[0];
    let action = completed
        .policy
        .request
        .candidates
        .iter()
        .find(|candidate| candidate.candidate_id == id("action.read"))
        .expect("action");
    assert_eq!(
        action.calibrated_confidence.raw(),
        (checkpoint.activation_q24().expect("activation")[0] as u64) << 8
    );
}

#[test]
fn pending_cell_reopens_and_reads_only_original_receipt() {
    let directory = tempfile::tempdir().expect("directory");
    let value = fixture();
    let control = Arc::new(Mutex::new(ControlState::default()));
    control.lock().expect("control").failure = Some(NeuronModelError::Indeterminate);
    let capture = Arc::new(Mutex::new(Vec::new()));
    let mut cell = stage(
        directory.path(),
        &value,
        /*observation*/ 1,
        Arc::clone(&control),
        Arc::clone(&capture),
    );
    assert!(
        cell.complete(
            &neural_input(&value),
            value.inputs.intuition_request.clone()
        )
        .is_err()
    );
    assert!(capture.lock().expect("capture").is_empty());
    drop(cell);
    let mut reopened = stage(
        directory.path(),
        &value,
        /*observation*/ 1,
        Arc::clone(&control),
        capture,
    );
    let completed = reopened
        .complete(&neural_input(&value), value.inputs.intuition_request)
        .expect("original readback");
    assert_eq!(
        completed.policy.request.state_digest,
        completed.features.checkpoint().receipt.checkpoint_after
    );
    let state = control.lock().expect("control");
    assert_eq!((state.executions, state.reads), (1, 1));
}

struct PriorCompletion {
    scope: CellScopeV1,
    completion: Option<AgentdCellStageCompletionV1>,
}
impl AgentdCellStageV1 for PriorCompletion {
    fn scope(&self) -> &CellScopeV1 {
        &self.scope
    }
    fn complete(
        &mut self,
        _: &CanonicalPortInputV1,
        _: CalibratedDecisionRequestV1,
    ) -> Result<AgentdCellStageCompletionV1, CanonicalPortFailureV1> {
        Ok(self.completion.take().expect("one completion"))
    }
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn previous_completion_cannot_supply_new_input_or_template() {
    for change in ["snapshot", "candidates", "ndu", "template"] {
        let directory = tempfile::tempdir().expect("directory");
        let mut value = fixture();
        let mut cell = stage(
            directory.path(),
            &value,
            /*observation*/ 1,
            Arc::new(Mutex::new(ControlState::default())),
            Arc::new(Mutex::new(Vec::new())),
        );
        let mut input = neural_input(&value);
        let completion = cell
            .complete(&input, value.inputs.intuition_request.clone())
            .expect("actual prior completion");
        let scope = cell.scope().clone();
        match change {
            "snapshot" => input.snapshot_digest = digest("new snapshot"),
            "candidates" => input.candidate_set_digest = digest("new candidates"),
            "ndu" => input.predecessor_digest = digest("new ndu"),
            "template" => value.inputs.intuition_request.sequence += 1,
            _ => unreachable!(),
        }
        let mut ports = AgentdOwnerPortsV1::new(value.inputs, /*evaluation_source*/ None);
        ports.cell_stage = Some((
            crate::AgentdCanonicalCellScopesV1::Single(scope.clone()),
            crate::AgentdCanonicalCellStageV3::Single(crate::AgentdCanonicalCellStageV2::Sparse(
                Box::new(PriorCompletion {
                    scope,
                    completion: Some(completion),
                }),
            )),
        ));
        let runner = AgentdIntelligenceProductRunnerV1::new(
            directory.path().join("unused-authority"),
            authority_verifier(),
        )
        .expect("managed worker");
        let expected = AgentdOwnerPortsV1::reject(input.stage, "committed Cell input changed");
        let result = runner
            .spawn_owner_work(move || {
                ports.cell_execution = Some((
                    tokio::runtime::Handle::current(),
                    Instant::now() + Duration::from_secs(10),
                ));
                ports.collect_neural_signal(&input)
            })
            .expect("permit")
            .await
            .expect("worker");
        assert_eq!(
            result.expect_err("prior completion rejected after actual port call"),
            expected
        );
    }
}

struct ScopeSwitch {
    expected: CellScopeV1,
    inner: Box<dyn AgentdCellStageV1>,
    queries: Arc<AtomicUsize>,
}
impl AgentdCellStageV1 for ScopeSwitch {
    fn scope(&self) -> &CellScopeV1 {
        if self.queries.fetch_add(1, Ordering::SeqCst) < 2 {
            &self.expected
        } else {
            self.inner.scope()
        }
    }
    fn complete(
        &mut self,
        input: &CanonicalPortInputV1,
        template: CalibratedDecisionRequestV1,
    ) -> Result<AgentdCellStageCompletionV1, CanonicalPortFailureV1> {
        self.inner.complete(input, template)
    }
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn checked_scope_cannot_switch_before_committed_output_consumption() {
    let value = fixture();
    let mut foreign = fixture();
    foreign.inputs.objective_profile.principal_scope_digest = digest("foreign principal");
    let directory = tempfile::tempdir().expect("directory");
    let capture = Arc::new(Mutex::new(Vec::new()));
    let inner = stage(
        directory.path(),
        &foreign,
        /*observation*/ 1,
        Arc::new(Mutex::new(ControlState::default())),
        Arc::clone(&capture),
    );
    let mut expected = inner.scope().clone();
    expected.principal_digest = value.inputs.objective_profile.principal_scope_digest;
    let queries = Arc::new(AtomicUsize::new(0));
    let cell = Box::new(ScopeSwitch {
        expected,
        inner,
        queries: Arc::clone(&queries),
    });
    let checked_scope = cell.scope().clone();
    let authority = directory.path().join("authority.json");
    write_authority_file(
        &authority,
        &value.owners,
        value.request.snapshot.revocation_frontier_digest(),
    );
    let runner =
        AgentdIntelligenceProductRunnerV1::new(authority, authority_verifier()).expect("runner");
    let record = live_record(&value);
    let result = runner
        .prepare_cell_for_run_start(
            &record,
            value.request,
            value.inputs,
            checked_scope.clone(),
            cell,
            /*selected_evaluation*/ None,
        )
        .await;
    assert!(matches!(
        result,
        Err(AgentdIntelligenceProductError::Canonical(_))
    ));
    assert_eq!(queries.load(Ordering::SeqCst), 2);
    let captured = capture.lock().expect("capture");
    assert_eq!(captured.len(), 1);
    assert_ne!(captured[0].partition_snapshot.scope, checked_scope);
}

#[test]
fn committed_operation_cannot_be_relabelled_with_new_snapshot_or_candidates() {
    let directory = tempfile::tempdir().expect("directory");
    let value = fixture();
    let control = Arc::new(Mutex::new(ControlState::default()));
    let capture = Arc::new(Mutex::new(Vec::new()));
    let mut cell = stage(
        directory.path(),
        &value,
        /*observation*/ 1,
        Arc::clone(&control),
        Arc::clone(&capture),
    );
    let original = neural_input(&value);
    cell.complete(&original, value.inputs.intuition_request.clone())
        .expect("original commit");
    for change_snapshot in [true, false] {
        let mut changed = original.clone();
        if change_snapshot {
            changed.snapshot_digest = digest("new snapshot");
        } else {
            changed.candidate_set_digest = digest("new candidates");
        }
        assert!(matches!(
            cell.complete(&changed, value.inputs.intuition_request.clone()),
            Err(CanonicalPortFailureV1 {
                class: CanonicalPortFailureClassV1::Rejected,
                ..
            })
        ));
    }
    assert_eq!(
        (
            control.lock().expect("control").executions,
            capture.lock().expect("capture").len()
        ),
        (1, 1)
    );
}

#[test]
fn fresh_expired_never_dispatches_and_pending_expired_only_reads_original() {
    for pending in [false, true] {
        let directory = tempfile::tempdir().expect("directory");
        let value = fixture();
        let control = Arc::new(Mutex::new(ControlState::default()));
        let capture = Arc::new(Mutex::new(Vec::new()));
        let mut cell = stage(
            directory.path(),
            &value,
            /*observation*/ 1,
            Arc::clone(&control),
            Arc::clone(&capture),
        );
        if pending {
            control.lock().expect("control").failure = Some(NeuronModelError::Indeterminate);
            assert!(
                cell.complete(
                    &neural_input(&value),
                    value.inputs.intuition_request.clone()
                )
                .is_err()
            );
        }
        drop(cell);
        control.lock().expect("clock").now_micros = Some(2000);
        let mut reopened = stage(
            directory.path(),
            &value,
            /*observation*/ 1,
            Arc::clone(&control),
            Arc::clone(&capture),
        );
        let before = std::fs::metadata(directory.path().join("journal"))
            .expect("journal metadata")
            .len();
        for _ in 0..2 {
            let result = reopened.complete(
                &neural_input(&value),
                value.inputs.intuition_request.clone(),
            );
            assert!(matches!(
                result,
                Err(CanonicalPortFailureV1 {
                    class: CanonicalPortFailureClassV1::TimedOut,
                    ..
                })
            ));
        }
        let state = control.lock().expect("control");
        assert_eq!(
            (state.executions, state.reads),
            if pending { (1, 1) } else { (0, 0) }
        );
        assert!(capture.lock().expect("capture").is_empty());
        if !pending {
            assert_eq!(
                std::fs::metadata(directory.path().join("journal"))
                    .expect("journal metadata")
                    .len(),
                before
            );
        }
    }
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn cell_policy_consumes_profile_forced_slow_path() {
    let value = fixture();
    let directory = tempfile::tempdir().expect("directory");
    let authority = directory.path().join("authority.json");
    write_authority_file(
        &authority,
        &value.owners,
        value.request.snapshot.revocation_frontier_digest(),
    );
    let runner =
        AgentdIntelligenceProductRunnerV1::new(authority, authority_verifier()).expect("runner");
    let control = Arc::new(Mutex::new(ControlState::default()));
    control.lock().expect("control").risk_rule = Some(CanonicalRiskRuleV1::AlwaysSlowPath);
    let cell = stage(
        directory.path(),
        &value,
        /*observation*/ 3,
        control,
        Arc::new(Mutex::new(Vec::new())),
    );
    let record = live_record(&value);
    let completed = runner
        .prepare_cell_for_run_start(
            &record,
            value.request,
            value.inputs,
            cell.scope().clone(),
            cell,
            /*selected_evaluation*/ None,
        )
        .await
        .expect("profile-routed continuation");
    assert!(matches!(
        completed.outcome,
        AgentdIntelligenceProductOutcomeV1::SlowPath
    ));
    assert!(matches!(
        decide_calibrated_v2(completed.policy.request.clone())
            .expect("historical route")
            .disposition,
        CalibratedDispositionV1::Selected(_)
    ));
    assert!(matches!(
        decide_calibrated_v4(completed.policy.request, &completed.policy.product.profile)
            .expect("product route")
            .disposition,
        ProductionDispositionV1::SlowPath(_)
    ));
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn expired_durable_run_and_extended_cell_window_refuse_dispatch() {
    let directory = tempfile::tempdir().expect("directory");
    let value = fixture();
    let control = Arc::new(Mutex::new(ControlState::default()));
    let mut cell = stage(
        directory.path(),
        &value,
        /*observation*/ 1,
        Arc::clone(&control),
        Arc::new(Mutex::new(Vec::new())),
    );
    let mut input = neural_input(&value);
    input.budget_micros = 1;
    assert!(
        cell.complete(&input, value.inputs.intuition_request.clone())
            .is_err()
    );
    let runner = AgentdIntelligenceProductRunnerV1::new(
        directory.path().join("unused-authority"),
        authority_verifier(),
    )
    .expect("runner");
    let mut record = live_record(&value);
    record.admission.deadline_unix_micros = 1;
    record.authentication.expires_at_ms = 1;
    assert!(matches!(
        runner
            .prepare_cell_for_run_start(
                &record,
                value.request,
                value.inputs,
                cell.scope().clone(),
                cell,
                /*selected_evaluation*/ None,
            )
            .await,
        Err(AgentdIntelligenceProductError::TimedOut)
    ));
    assert_eq!(control.lock().expect("control").executions, 0);
}

#[path = "intelligence_cell_execution_tests.rs"]
mod execution_lifetime;
