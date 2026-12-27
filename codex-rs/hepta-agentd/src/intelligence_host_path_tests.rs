//! Exercise the same policy dispatch used by ObjectiveStart, including host identity.
use super::selected_evaluation::ReturnMode;
use super::selected_evaluation::add_alternate;
use super::selected_evaluation::selected_port;
use super::selected_evaluation::two_actions;
use super::*;
use crate::AgentdCellStageV1;
use crate::AgentdError;
use crate::AgentdIdentity;
use crate::AgentdIntelligenceInvocationProviderV1;
use crate::AgentdIntelligenceInvocationV1;
use crate::AgentdRunStartPolicySourceV1;
use crate::intelligence_run_binding::InvocationSource;
use codex_hepta_learning_ledger::RunStartRecordV1;
use std::sync::Arc;
use std::sync::Mutex;

#[path = "intelligence_run_journal_tests.rs"]
mod journal;

#[derive(Clone, Copy)]
enum Source<'a> {
    Provider,
    Committed(&'a journal::Batch),
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(super) enum Mode {
    Supplied,
    Cell,
    Missing,
    Foreign,
    EvaluationError,
    AbsentEvaluation,
    Alternate,
}

struct Provider {
    mode: Mode,
    invocation: Mutex<Option<AgentdIntelligenceInvocationV1>>,
    cell: Mutex<Option<Box<dyn AgentdCellStageV1>>>,
    selected: Mutex<Option<Box<dyn crate::AgentdSelectedEvaluationPortV1>>>,
}

impl AgentdIntelligenceInvocationProviderV1 for Provider {
    fn build(
        &self,
        _identity: &AgentdIdentity,
        _record: &RunStartRecordV1,
    ) -> Result<AgentdIntelligenceInvocationV1, AgentdError> {
        self.invocation
            .lock()
            .expect("one invocation")
            .take()
            .ok_or_else(|| AgentdError::Invalid("duplicate build".to_string()))
    }

    fn run_start_policy_source(&self) -> AgentdRunStartPolicySourceV1 {
        match self.mode {
            Mode::Supplied => AgentdRunStartPolicySourceV1::Supplied,
            Mode::Cell
            | Mode::Alternate
            | Mode::Missing
            | Mode::Foreign
            | Mode::EvaluationError
            | Mode::AbsentEvaluation => AgentdRunStartPolicySourceV1::CommittedCell,
        }
    }

    fn cell_stage(
        &self,
        _identity: &AgentdIdentity,
        _record: &RunStartRecordV1,
    ) -> Result<Box<dyn AgentdCellStageV1>, AgentdError> {
        assert_ne!(self.mode, Mode::Supplied);
        self.cell
            .lock()
            .expect("one host")
            .take()
            .ok_or_else(|| AgentdError::Invalid("missing cell".to_string()))
    }

    fn selected_evaluation(
        &self,
        _identity: &AgentdIdentity,
        _record: &RunStartRecordV1,
    ) -> Result<Option<Box<dyn crate::AgentdSelectedEvaluationPortV1>>, AgentdError> {
        match self.mode {
            Mode::Cell | Mode::Alternate => Ok(self.selected.lock().expect("one evaluator").take()),
            Mode::AbsentEvaluation => Ok(None),
            Mode::EvaluationError => Err(AgentdError::Invalid("missing evaluation".to_string())),
            Mode::Missing | Mode::Foreign | Mode::Supplied => {
                panic!("rejected before evaluator access")
            }
        }
    }
}

pub(super) async fn exercise(mode: Mode) {
    exercise_source(mode, Source::Provider).await;
}

async fn exercise_source(mode: Mode, source: Source<'_>) {
    use codex_hepta_contracts::AgentId;
    use codex_hepta_fleet::ResourceBudget;
    use codex_hepta_paths::HeptaFleetRoot;

    let mut fixture = if matches!(source, Source::Committed(_)) {
        let mut owners = owner_bindings();
        let evaluator = owners
            .iter_mut()
            .find(|owner| owner.owner_id == id("learning.eval"))
            .expect("evaluation owner");
        evaluator.key_digest = super::evaluation_tests::fixture_evaluator_key_digest();
        if mode != Mode::Alternate {
            evaluator.key_epoch = 1;
        }
        let current = journal::current_fixture(owners).await;
        if mode == Mode::Alternate {
            add_alternate(current)
        } else {
            current
        }
    } else if mode == Mode::Alternate {
        two_actions()
    } else {
        let mut owners = owner_bindings();
        let evaluator = owners
            .iter_mut()
            .find(|owner| owner.owner_id.as_str() == "learning.eval")
            .expect("evaluation owner");
        evaluator.key_digest = super::evaluation_tests::fixture_evaluator_key_digest();
        evaluator.key_epoch = 1;
        fixture_with_owners(owners)
    };
    if matches!(source, Source::Committed(_)) && mode == Mode::Alternate {
        fixture.request.run_id = id("run:committed-alternate");
        fixture.inputs.intuition_request.decision_id = fixture.request.run_id.clone();
    }
    let mut eval_binding = AgentdEvaluationBindingV1 {
        run_id: fixture.request.run_id.clone(),
        objective_digest: fixture.request.snapshot.objective_digest(),
        snapshot_digest: fixture.request.snapshot.digest(),
        context_receipt_digest: compile(fixture.inputs.context_request.clone())
            .expect("actual context compiler")
            .context_digest,
        candidate_set_digest: codex_hepta_intelligence::build_legal_candidates(
            fixture.request.legal_candidates.clone(),
        )
        .expect("actual legal candidates")
        .candidate_set_digest,
        selected_candidate_id: fixture.inputs.evaluation_request.candidate_id.clone(),
    };
    // Both candidates belong to one authenticated evaluator and one activation.
    let activation = wall_clock_ms().expect("clock");
    let (evaluation_trust, signed_evaluation) =
        super::evaluation_tests::evidence_fixture(&eval_binding, activation);
    let observed = std::sync::Arc::new(Mutex::new(Vec::new()));
    // Keep valid A material on the input for both the missing port and A -> B.
    // The original Cell success case must also work without any prebuilt input.
    fixture.inputs.signed_evaluation = (mode != Mode::Cell).then(|| signed_evaluation.clone());
    let selected = match mode {
        Mode::Foreign if matches!(source, Source::Committed(_)) => Some(selected_port(
            vec![signed_evaluation],
            Arc::clone(&observed),
            ReturnMode::Exact,
        )),
        Mode::Cell | Mode::Alternate => {
            let mut qualified = vec![signed_evaluation];
            if mode == Mode::Alternate {
                assert_eq!(eval_binding.selected_candidate_id, id("action.read"));
                eval_binding.selected_candidate_id = id("action.read.alternate");
                let (_, alternate) =
                    super::evaluation_tests::evidence_fixture(&eval_binding, activation);
                assert_eq!(qualified[0].bundle.evaluator, alternate.bundle.evaluator);
                qualified.push(alternate);
            }
            Some(selected_port(
                qualified,
                std::sync::Arc::clone(&observed),
                ReturnMode::Exact,
            ))
        }
        Mode::Supplied
        | Mode::Foreign
        | Mode::Missing
        | Mode::EvaluationError
        | Mode::AbsentEvaluation => None,
    };
    let tmp = tempfile::tempdir().expect("temporary authority root");
    let root = tmp.path().canonicalize().expect("absolute path");
    let fleet = HeptaFleetRoot::parse(root.join("fleet")).expect("fleet");
    let agent_id = AgentId::parse("00000000-0000-4000-8000-000000000032").expect("test agent");
    let layout = fleet.layout().agent(&agent_id);
    let running = fixture.request.snapshot.body_generation().get();
    let identity = crate::AgentdIdentity {
        agent_id,
        spawn_generation: running.checked_sub(1).expect("spawn predecessor"),
        home_root: layout.home_root().to_owned(),
        run_root: layout.run_root().to_owned(),
        fleet_root: root.join("fleet"),
        workspace: root.join("work"),
        control_socket: root.join("control.sock"),
        app_server_socket: root.join("app.sock"),
        resources: ResourceBudget::local_default(),
        layout,
    };
    let local = identity.agent_id.to_string();
    let mut record = run_record(&fixture, &local);
    record.snapshot.objective_digest = fixture.request.snapshot.objective_digest();
    record.snapshot.authority_epoch = fixture.request.snapshot.authority_epoch();
    record.snapshot.generation = running;
    let fence = crate::state::objective_run_fence(&identity, running);
    record.snapshot.fence_digest = Digest32::from_str(&fence).expect("durable fence");
    record.admission.deadline_unix_micros = (wall_clock_ms().expect("clock") + 60_000) * 1000;
    record.authentication.expires_at_ms = record.admission.deadline_unix_micros / 1000;

    let record = match source {
        Source::Provider => record,
        Source::Committed(_) => journal::publish_and_reopen(&root, &fixture, record),
    };
    let authority = root.join("authority.json");
    write_authority_file(
        &authority,
        &fixture.owners,
        fixture.request.snapshot.revocation_frontier_digest(),
    );
    let capture = std::sync::Arc::new(Mutex::new(Vec::new()));
    let owner = if mode == Mode::Foreign {
        "agent.product"
    } else {
        &local
    };
    let cell = cell::support::stage_for_agent(
        &root,
        &fixture,
        if mode == Mode::Alternate { 1 } else { 3 },
        std::sync::Arc::new(std::sync::Mutex::new(cell::support::ControlState::default())),
        std::sync::Arc::clone(&capture),
        owner,
    );
    let invocation = crate::AgentdIntelligenceInvocationV1 {
        request: fixture.request,
        inputs: fixture.inputs,
        intuition_product: None,
    };
    invocation
        .validate(&identity, &record)
        .expect("matching Running generation");
    let mut shifted = record.clone();
    shifted.snapshot.generation = identity.spawn_generation;
    assert!(invocation.validate(&identity, &shifted).is_err());
    shifted.snapshot.generation = running;
    shifted.snapshot.fence_digest = digest("foreign process fence");
    assert!(invocation.validate(&identity, &shifted).is_err());
    let runner = AgentdIntelligenceProductRunnerV1::new(authority, authority_verifier())
        .expect("registered seven-owner runner")
        .with_evaluation_trust(evaluation_trust)
        .expect("activated independent evaluator trust");
    let factory = match source {
        Source::Provider => InvocationSource::Provider(Arc::new(Provider {
            mode,
            invocation: Mutex::new(Some(invocation)),
            cell: Mutex::new(match mode {
                Mode::Missing | Mode::Supplied => None,
                Mode::Cell
                | Mode::Alternate
                | Mode::Foreign
                | Mode::EvaluationError
                | Mode::AbsentEvaluation => Some(cell),
            }),
            selected: Mutex::new(selected),
        })),
        Source::Committed(batch) => batch.stage((
            identity.clone(),
            record.clone(),
            crate::AgentdCommittedRunV1 {
                request: invocation.request,
                inputs: invocation.inputs,
                cell: crate::AgentdCanonicalCellStageV3::Single(
                    crate::AgentdCanonicalCellStageV2::Sparse(cell),
                ),
                evaluation: selected.expect("obligatory evaluation port"),
            },
        )),
    };
    let (invocation, ports) = factory
        .build(&identity, &record)
        .expect("open for RunStart");
    if let Source::Committed(batch) = source {
        batch.after_build(&identity, &record).await;
        assert!(invocation.inputs.signed_evaluation.is_none());
        assert!(invocation.intuition_product.is_none());
    }
    let budget = AgentdInvocationBudgetV1::reserve_published(&runner, &record)
        .expect("one reservation for both owner stages");
    let held = Arc::clone(&runner.worker_slots)
        .try_acquire_many_owned(3)
        .expect("occupy the other worker permits");
    let result = invocation
        .prepare_for_host(&identity, &record, ports, &runner, budget)
        .await;
    drop(held);
    assert_eq!(runner.worker_slots.available_permits(), MAX_CANONICAL_OWNER_WORKERS);
    let expected = match mode {
        Mode::Missing => Some("missing cell"),
        Mode::Foreign => Some("agentd.intelligence.cell_scope_mismatch"),
        Mode::EvaluationError => Some("missing evaluation"),
        Mode::AbsentEvaluation => Some("agentd.intelligence.selected_evaluation_required"),
        Mode::Cell | Mode::Alternate | Mode::Supplied => None,
    };
    if let Some(reason) = expected {
        let message = match result {
            Err(AgentdError::Invalid(message)) => message,
            Ok(receipt) => {
                assert!(matches!(
                    receipt.outcome,
                    AgentdIntelligenceProductOutcomeV1::Ready(_)
                ));
                panic!(
                    "unexpected Ready for {mode:?} after {} Cell commits",
                    capture.lock().expect("commits").len()
                );
            }
            Err(error) => panic!("wrong failure for {mode:?}: {error}"),
        };
        assert_eq!(message, reason);
        assert!(capture.lock().expect("no commit").is_empty());
        assert!(observed.lock().expect("no evaluation").is_empty());
        return;
    }
    let completed = result.expect("owner preparation");
    let committed = matches!(mode, Mode::Cell | Mode::Alternate);
    let expected_calls = if committed {
        vec![eval_binding]
    } else {
        Vec::new()
    };
    assert_eq!(
        *observed.lock().expect("evaluation bindings"),
        expected_calls
    );
    assert_eq!(completed.intuition_product.is_some(), committed);
    assert_eq!(
        capture.lock().expect("committed").len(),
        usize::from(committed)
    );
    let AgentdIntelligenceProductOutcomeV1::Ready(prepared) = completed.outcome else {
        panic!("expected ready fixture");
    };
    if mode == Mode::Alternate {
        assert_eq!(
            prepared.envelope.decision.decision,
            codex_hepta_intelligence::AdvisoryDecisionV1::Selected {
                candidate_id: id("action.read.alternate"),
                propensity: ProbabilityQ32::ONE,
            }
        );
    }
    assert_eq!(prepared.run_snapshot().generation, running);
    assert_eq!(prepared.context_attachment().generation, running);
    assert_eq!(prepared.run_snapshot().fence_digest, fence);
    assert_eq!(prepared.context_attachment().fence_digest, fence);
    let cap = (record.admission.deadline_unix_micros / 1000).min(record.authentication.expires_at_ms);
    assert!(prepared.run_snapshot().deadline_ms <= cap);
    assert_eq!(prepared.context_attachment().deadline_ms, prepared.run_snapshot().deadline_ms);
    prepared.require_live_budget().expect("owner work within original budget");
    let mut exhausted = prepared;
    exhausted.preparation_deadline = tokio::time::Instant::now();
    assert!(matches!(
        exhausted.require_live_budget(),
        Err(AgentdIntelligenceProductError::TimedOut)
    ));
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn supplied_policy_stays_on_the_original_run_start_path() {
    exercise(Mode::Supplied).await;
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn missing_owner_does_not_use_supplied_scores() {
    exercise(Mode::Missing).await;
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn foreign_cell_cannot_prepare_a_local_run() {
    exercise(Mode::Foreign).await;
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn missing_selected_evaluator_does_not_use_a_prebuilt_evaluation() {
    exercise(Mode::EvaluationError).await;
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn committed_host_requires_selected_evaluator_despite_prebuilt_material() {
    exercise(Mode::AbsentEvaluation).await;
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn committed_host_uses_actual_alternate_despite_prebuilt_original() {
    exercise(Mode::Alternate).await;
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn reopened_runs_evaluate_only_the_selected_action() {
    let batch = journal::Batch::new(/*size*/ 2);
    tokio::join!(
        exercise_source(Mode::Cell, Source::Committed(&batch)),
        exercise_source(Mode::Alternate, Source::Committed(&batch)),
    );
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn reopened_run_rejects_foreign_cell_before_execution_or_evaluation() {
    let batch = journal::Batch::new(/*size*/ 1);
    exercise_source(Mode::Foreign, Source::Committed(&batch)).await;
}
