use super::*;
use std::sync::Arc;
use std::sync::Mutex;

#[path = "intelligence_staged_test_support.rs"]
mod support;

#[path = "intelligence_neuron_bridge_tests.rs"]
mod neuron_bridge_tests;
use support::*;

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn staged_owners_use_actual_ndu_selection_context_and_return_bound_state() {
    let mut value = staged_fixture();
    let old_ndu = value.inputs.neural_tick.ndu_digest;
    value.inputs.utility_contributions.contributions[0].support_digest = digest("new live utility");
    let actual_ndu = evaluate_candidates_with_policy(
        value.inputs.utility_contributions.clone(),
        value.inputs.utility_profile.clone(),
        value.inputs.utility_scalarization.clone(),
        value.inputs.utility_policy.clone(),
    )
    .unwrap();
    assert_ne!(actual_ndu.evaluation_digest_v2, old_ndu);
    // Deliberately unusable ingress evaluation identity; it is never passed to
    // the staged evaluator, which receives the real selected ID instead.
    value.inputs.evaluation_request.candidate_id = id("not.the.actual.selection");
    value.inputs.context_request.items[0].content_digest = digest("late actual context");
    let now = wall_clock_ms().unwrap();
    let tmp = tempfile::tempdir().unwrap();
    let runner = runner(&value, tmp.path().join("authority.json"), now);
    let observed = Arc::new(Mutex::new(Observations::default()));
    let expected_context = compile(value.inputs.context_request.clone()).unwrap();
    let inputs = staged_inputs(value.inputs, Mode::Valid, Arc::clone(&observed), now, None);
    let outcome = prepare(&runner, value.request, inputs).await.unwrap();
    let AgentdIntelligenceProductOutcomeV1::Ready(prepared) = outcome else {
        panic!("real signed owner chain must reach Ready");
    };
    assert!(!prepared.envelope.authority.grants_any());
    let state = prepared.neural_state().expect("complete staged state");
    assert_eq!(state.run_id(), &prepared.envelope.run_id);
    assert_eq!(state.snapshot_digest(), prepared.envelope.snapshot_digest);
    assert_eq!(
        state.candidate_set_digest(),
        prepared.envelope.candidate_set_digest
    );
    assert_eq!(state.envelope_digest(), prepared.envelope.envelope_digest);
    assert_eq!(state.tick().ndu_digest, actual_ndu.evaluation_digest_v2);
    assert_eq!(
        state.checkpoint().digest(),
        prepared.envelope.neural_receipt_digest
    );
    assert_eq!(
        state.receipt().checkpoint_after,
        state.checkpoint().digest()
    );
    assert_eq!(state.tick().drive_q24[0], 2 * Q24);
    let (checkpoint, receipt) = sparse_tick(state.config(), state.tick(), None).unwrap();
    assert_eq!(state.checkpoint(), &checkpoint);
    assert_eq!(state.receipt(), &receipt);
    let observed = observed.lock().unwrap();
    assert_eq!(observed.calls, vec!["neural", "evaluation"]);
    assert_eq!(observed.utility.as_ref(), Some(&actual_ndu));
    assert_eq!(observed.context.as_ref(), Some(&expected_context));
    assert_eq!(
        observed.selection.as_ref().unwrap().disposition,
        CalibratedDispositionV1::Selected(id("action.read"))
    );
}

#[tokio::test]
async fn staged_neural_builder_cannot_substitute_the_actual_ndu_predecessor() {
    let value = staged_fixture();
    let now = wall_clock_ms().unwrap();
    let tmp = tempfile::tempdir().unwrap();
    let runner = runner(&value, tmp.path().join("authority.json"), now);
    let observed = Arc::new(Mutex::new(Observations::default()));
    let inputs = staged_inputs(
        value.inputs,
        Mode::WrongNeuralPredecessor,
        Arc::clone(&observed),
        now,
        None,
    );
    let result = prepare(&runner, value.request, inputs).await;
    assert!(matches!(
        result,
        Err(AgentdIntelligenceProductError::Canonical(
            CanonicalIntelligenceError::PortFailure {
                stage: CanonicalStageV1::NeuralSignalCollected,
                class: CanonicalPortFailureClassV1::Rejected,
                ..
            }
        ))
    ));
    assert_eq!(observed.lock().unwrap().calls, vec!["neural"]);
}

#[tokio::test]
async fn staged_callback_errors_preserve_owner_failure_and_never_deliver_partial_state() {
    for (mode, stage, calls) in [
        (
            Mode::NeuralUnavailable,
            CanonicalStageV1::NeuralSignalCollected,
            vec!["neural"],
        ),
        (
            Mode::EvaluationUnavailable,
            CanonicalStageV1::EvaluationAdmitted,
            vec!["neural", "evaluation"],
        ),
    ] {
        let value = staged_fixture();
        let now = wall_clock_ms().unwrap();
        let tmp = tempfile::tempdir().unwrap();
        let runner = runner(&value, tmp.path().join("authority.json"), now);
        let observed = Arc::new(Mutex::new(Observations::default()));
        let inputs = staged_inputs(value.inputs, mode, Arc::clone(&observed), now, None);
        let result = prepare(&runner, value.request, inputs).await;
        assert!(
            matches!(result, Err(AgentdIntelligenceProductError::Canonical(
            CanonicalIntelligenceError::PortFailure {
                stage: actual,
                class: CanonicalPortFailureClassV1::Unavailable,
                ..
            }
        )) if actual == stage)
        );
        assert_eq!(observed.lock().unwrap().calls, calls);
    }
}

#[tokio::test]
async fn staged_evaluation_still_verifies_actual_candidate_context_run_and_signature() {
    for mode in [
        Mode::WrongContext,
        Mode::WrongCandidate,
        Mode::WrongRun,
        Mode::CorruptSignature,
    ] {
        let value = staged_fixture();
        let now = wall_clock_ms().unwrap();
        let tmp = tempfile::tempdir().unwrap();
        let runner = runner(&value, tmp.path().join("authority.json"), now);
        let observed = Arc::new(Mutex::new(Observations::default()));
        let inputs = staged_inputs(value.inputs, mode, Arc::clone(&observed), now, None);
        let result = prepare(&runner, value.request, inputs).await;
        assert!(
            matches!(
                result,
                Err(AgentdIntelligenceProductError::Canonical(
                    CanonicalIntelligenceError::PortFailure {
                        stage: CanonicalStageV1::EvaluationAdmitted,
                        class: CanonicalPortFailureClassV1::Rejected,
                        ..
                    }
                ))
            ),
            "untrusted staged evidence passed for {mode:?}"
        );
        assert_eq!(observed.lock().unwrap().calls, vec!["neural", "evaluation"]);
    }
}

#[tokio::test]
async fn staged_abstention_and_slow_path_never_call_evaluator_or_deliver_state() {
    for abstain in [true, false] {
        let mut value = staged_fixture();
        if abstain {
            value.inputs.intuition_request.candidates[0].hard_veto = true;
        } else {
            value.inputs.intuition_request.risk_class = RiskClass::High;
        }
        let request = &mut value.inputs.intuition_request;
        request.completeness.candidate_set_digest =
            canonical_candidate_set_digest_v1(&request.candidates).unwrap();
        request.completeness.canonical_order_digest =
            canonical_candidate_order_digest_v1(&request.candidates).unwrap();
        let now = wall_clock_ms().unwrap();
        let tmp = tempfile::tempdir().unwrap();
        let runner = runner(&value, tmp.path().join("authority.json"), now);
        let observed = Arc::new(Mutex::new(Observations::default()));
        let inputs = staged_inputs(
            value.inputs,
            Mode::EvaluationUnavailable,
            Arc::clone(&observed),
            now,
            None,
        );
        let outcome = prepare(&runner, value.request, inputs).await.unwrap();
        assert!(matches!(
            (abstain, outcome),
            (true, AgentdIntelligenceProductOutcomeV1::Abstained)
                | (false, AgentdIntelligenceProductOutcomeV1::SlowPath)
        ));
        assert_eq!(observed.lock().unwrap().calls, vec!["neural"]);
    }
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn staged_timeout_drops_partial_checkpoint_and_retains_worker_permit() {
    let mut value = staged_fixture();
    value.request.budget = CanonicalBudgetV1 {
        total_micros: 1_000_000,
        objective_micros: 100_000,
        utility_micros: 100_000,
        neural_micros: 100_000,
        prompt_micros: 100_000,
        intuition_micros: 100_000,
        context_micros: 100_000,
        evaluation_micros: 400_000,
    };
    let now = wall_clock_ms().unwrap();
    let tmp = tempfile::tempdir().unwrap();
    let runner = Arc::new(runner(&value, tmp.path().join("authority.json"), now));
    let observed = Arc::new(Mutex::new(Observations::default()));
    let (release, gate) = std::sync::mpsc::sync_channel(1);
    let inputs = staged_inputs(
        value.inputs,
        Mode::Valid,
        Arc::clone(&observed),
        now,
        Some(gate),
    );
    let worker_runner = Arc::clone(&runner);
    let task = tokio::spawn(async move { prepare(&worker_runner, value.request, inputs).await });
    timeout(Duration::from_secs(5), async {
        while observed.lock().unwrap().calls.len() < 2 {
            tokio::task::yield_now().await;
        }
    })
    .await
    .unwrap();
    let result = timeout(Duration::from_secs(5), task)
        .await
        .unwrap()
        .unwrap();
    assert!(matches!(
        result,
        Err(AgentdIntelligenceProductError::TimedOut)
    ));
    assert_eq!(
        runner.worker_slots.available_permits(),
        MAX_CANONICAL_OWNER_WORKERS - 1
    );
    release.send(()).unwrap();
    timeout(Duration::from_secs(5), async {
        while runner.worker_slots.available_permits() != MAX_CANONICAL_OWNER_WORKERS {
            tokio::task::yield_now().await;
        }
    })
    .await
    .unwrap();
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn staged_final_currentness_fence_rejects_state_after_owner_rotation() {
    let mut value = staged_fixture();
    let now = wall_clock_ms().unwrap();
    let tmp = tempfile::tempdir().unwrap();
    let authority = tmp.path().join("authority.json");
    let runner = Arc::new(runner(&value, authority.clone(), now));
    let observed = Arc::new(Mutex::new(Observations::default()));
    let (release, gate) = std::sync::mpsc::sync_channel(1);
    let inputs = staged_inputs(
        value.inputs,
        Mode::Valid,
        Arc::clone(&observed),
        now,
        Some(gate),
    );
    let frontier = value.request.snapshot.revocation_frontier_digest();
    let worker_runner = Arc::clone(&runner);
    let task = tokio::spawn(async move { prepare(&worker_runner, value.request, inputs).await });
    timeout(Duration::from_secs(5), async {
        while observed.lock().unwrap().calls.len() < 2 {
            tokio::task::yield_now().await;
        }
    })
    .await
    .unwrap();
    value
        .owners
        .iter_mut()
        .find(|owner| owner.owner_id.as_str() == "neuron.runtime")
        .unwrap()
        .generation = generation(8);
    write_authority_file(&authority, &value.owners, frontier);
    release.send(()).unwrap();
    let result = timeout(Duration::from_secs(5), task)
        .await
        .unwrap()
        .unwrap();
    assert!(matches!(
        result,
        Err(AgentdIntelligenceProductError::Canonical(_))
    ));
}

struct PlanOnlyProvider {
    plan: Mutex<Option<crate::AgentdStagedIntelligenceInvocationV1>>,
}

impl crate::AgentdIntelligenceInvocationProviderV1 for PlanOnlyProvider {
    fn build(
        &self,
        _: &crate::AgentdIdentity,
        _: &codex_hepta_learning_ledger::RunStartRecordV1,
    ) -> Result<crate::AgentdIntelligenceInvocationV1, crate::AgentdError> {
        panic!("ordinary invocation dispatch must call build_plan");
    }

    fn build_plan(
        &self,
        _: &crate::AgentdIdentity,
        _: &codex_hepta_learning_ledger::RunStartRecordV1,
    ) -> Result<crate::AgentdIntelligenceInvocationPlanV1, crate::AgentdError> {
        Ok(crate::AgentdIntelligenceInvocationPlanV1::Staged(
            self.plan.lock().unwrap().take().unwrap(),
        ))
    }
}

/// Exercises the same bounded provider dispatch and run-start preparation called
/// by Agentd::start_canonical_intelligence. It does not claim a daemon boot or an
/// installed production composer; the signed ObjectiveStart/Fleet gates remain.
#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn run_start_dispatches_staged_plan_and_preserves_the_durable_run_fence() {
    let value = staged_fixture();
    let now = wall_clock_ms().unwrap();
    let tmp = tempfile::tempdir().unwrap();
    let root = tmp.path();
    let runner = runner(&value, root.join("authority.json"), now);
    let fleet = codex_hepta_paths::HeptaFleetRoot::parse(root.join("fleet")).unwrap();
    let agent_id =
        codex_hepta_contracts::AgentId::parse("00000000-0000-4000-8000-000000000079").unwrap();
    let layout = fleet.layout().agent(&agent_id);
    let generation = value.request.snapshot.body_generation().get();
    let identity = crate::AgentdIdentity {
        agent_id,
        spawn_generation: generation - 1,
        home_root: layout.home_root().to_owned(),
        run_root: layout.run_root().to_owned(),
        fleet_root: root.join("fleet"),
        workspace: root.join("work"),
        control_socket: root.join("control.sock"),
        app_server_socket: root.join("app.sock"),
        resources: codex_hepta_fleet::ResourceBudget::local_default(),
        layout,
    };
    let mut record = crate::objective_runtime::test_run_start_record(
        value.request.run_id.as_str(),
        1,
        codex_hepta_learning_ledger::RunStartObjectiveDispositionV1::Compiled,
    );
    record.snapshot.objective_digest = value.request.snapshot.objective_digest();
    record.snapshot.authority_epoch = value.request.snapshot.authority_epoch();
    record.snapshot.generation = generation;
    record.snapshot.fence_digest =
        Digest32::from_str(&crate::state::objective_run_fence(&identity, generation)).unwrap();
    record.admission.deadline_unix_micros = (now + 60_000) * 1000;
    let observed = Arc::new(Mutex::new(Observations::default()));
    let crate::intelligence_staged::AgentdOwnerInputPlanV1::Staged { inputs, .. } =
        staged_inputs(value.inputs, Mode::Valid, observed, now, None)
    else {
        unreachable!()
    };
    let provider = Arc::new(PlanOnlyProvider {
        plan: Mutex::new(Some(crate::AgentdStagedIntelligenceInvocationV1 {
            request: value.request,
            inputs,
            intuition_product: None,
            semantic_prediction: None,
        })),
    });
    let plan = runner
        .build_invocation(provider, identity.clone(), record.clone())
        .await
        .unwrap();
    plan.validate(&identity, &record).unwrap();
    let mut foreign = record.clone();
    foreign.snapshot.fence_digest = digest("foreign durable fence");
    assert!(plan.validate(&identity, &foreign).is_err());
    let parts = plan.into_parts();
    let outcome = runner
        .prepare_plan_for_run_start(&record, parts.request, parts.inputs)
        .await
        .unwrap();
    let AgentdIntelligenceProductOutcomeV1::Ready(prepared) = outcome else {
        panic!("staged ready")
    };
    assert_eq!(prepared.run_snapshot().generation, generation);
    assert_eq!(
        prepared.run_snapshot().fence_digest,
        record.snapshot.fence_digest.to_string()
    );
    assert_eq!(
        prepared.neural_state().unwrap().envelope_digest(),
        prepared.envelope.envelope_digest
    );
}
