fn product_test_coordinator() -> AgentRunCoordinator {
    AgentRunCoordinator::compose_runtime(RuntimeComposition {
        agent_id: "agent.product".to_string(),
        supervisor_generation: 1,
        agentd_generation: 1,
        configuration_digest: digest("runtime-config").to_string(),
        ports_digest: digest("runtime-ports").to_string(),
        max_active_runs: 8,
    })
    .expect("test runtime coordinator")
}

use crate::AgentRunCoordinator;
#[cfg(feature = "qualification-legacy-learning-write")]
use crate::RunPhase;
use crate::RuntimeComposition;
#[cfg(feature = "qualification-legacy-learning-write")]
use std::fs::OpenOptions;

use super::*;
use codex_hepta_context_compiler::ContextItem;
use codex_hepta_context_compiler::ContextRole;
use codex_hepta_intelligence::CanonicalBudgetV1;
use codex_hepta_intelligence::CanonicalIntelligenceRunRequestV1;
use codex_hepta_intelligence::CanonicalIntelligenceSnapshotV1;
use codex_hepta_intelligence::CanonicalSnapshotRequestV1;
use codex_hepta_intelligence::LegalActionCandidateSetRequestV1;
use codex_hepta_intelligence::LegalActionCandidateV1;
use codex_hepta_intelligence::OwnerBindingV1;
use codex_hepta_intuition::AssignmentModeV1;
use codex_hepta_intuition::CalibratedActionCandidateV1;
use codex_hepta_intuition::CalibrationArtifactV1;
use codex_hepta_intuition::CandidateSetCompletenessBindingV1;
use codex_hepta_intuition::OodArtifactV1;
use codex_hepta_intuition::RiskClass;
use codex_hepta_intuition::canonical_candidate_order_digest_v1;
use codex_hepta_intuition::canonical_candidate_set_digest_v1;
#[cfg(feature = "qualification-legacy-learning-write")]
use codex_hepta_learning_ledger::AppendDisposition;
#[cfg(feature = "qualification-legacy-learning-write")]
use codex_hepta_learning_ledger::DurableLedger;
#[cfg(feature = "qualification-legacy-learning-write")]
use codex_hepta_learning_ledger::LedgerAnchor;
#[cfg(feature = "qualification-legacy-learning-write")]
use codex_hepta_learning_ledger::LedgerEvent;
#[cfg(feature = "qualification-legacy-learning-write")]
use codex_hepta_learning_ledger::LedgerRecovery;
use codex_hepta_ndu::AggregationOperator;
use codex_hepta_ndu::AxisAggregationRule;
use codex_hepta_ndu::AxisDirection;
use codex_hepta_ndu::AxisValue;
use codex_hepta_ndu::FeasibilityPosture;
use codex_hepta_ndu::RequiredOrganSet;
use codex_hepta_ndu::UtilityContribution;
use codex_hepta_ndu::evaluate_candidates_with_policy;
use codex_hepta_objective::ConstraintClass;
use codex_hepta_objective::ObjectiveAbstentionRuleProfileV1;
use codex_hepta_objective::ObjectiveActionProfileV1;
use codex_hepta_objective::ObjectiveConstraintComparatorV1;
use codex_hepta_objective::ObjectiveConstraintProfileV1;
use codex_hepta_objective::ObjectiveEvidenceProfileV1;
use codex_hepta_objective::ObjectiveEvidenceRequirementV1;
use codex_hepta_objective::ObjectivePredicateComparatorV1;
use codex_hepta_objective::ObjectivePredicateProfileV1;
use codex_hepta_objective::ObjectiveProvenanceV1;
use codex_hepta_objective::ObjectiveResourceAxisProfileV1;
use codex_hepta_objective::ObjectiveResourceProfileV1;
use codex_hepta_objective::ObjectiveResourcesV1;
use codex_hepta_objective::ObjectiveRiskClassV1;
use codex_hepta_objective::ObjectiveRiskProfileV1;
use codex_hepta_objective::ObjectiveRiskV1;
use codex_hepta_objective::ObjectiveRollbackClassV1;
use codex_hepta_objective::ObjectiveSoftDimensionProfileV1;
use codex_hepta_objective::ObjectiveSoftDimensionV1;
use codex_hepta_objective::ObjectiveSoftDirectionV1;
use codex_hepta_objective::ObjectiveSourceAuthenticationV1;
use codex_hepta_objective::ObjectiveSourceConstraintV1;
use codex_hepta_objective::ObjectiveSourcePredicateV1;
use codex_hepta_objective::ObjectiveSourceTrustV1;
use codex_hepta_objective::ObjectiveStructuredIntentV1;
use codex_hepta_objective::admit_and_compile_objective_v1;
use codex_hepta_objective::canonical_objective_intent_digest_v1;
use codex_hepta_prompt_optimizer::PromptCandidate;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::ProbabilityQ32;
use codex_hepta_types::Revision;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;

#[path = "intelligence_product_test_fixture.rs"]
mod fixture_support;
use fixture_support::*;

#[cfg(feature = "qualification-legacy-learning-write")]
#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn real_owner_product_path_records_decision_outcome_and_reopens() {
    let (fixture, evaluation_trust) = signed::signed_fixture();
    let temp = tempfile::tempdir().expect("tempdir");
    let authority = temp.path().join("intelligence-authority.json");
    write_authority_file(
        &authority,
        &fixture.owners,
        fixture.request.snapshot.revocation_frontier_digest(),
    );
    let runner = AgentdIntelligenceProductRunnerV1::new(authority, authority_verifier())
        .expect("runner")
        .with_evaluation_trust(evaluation_trust)
        .expect("host-root evaluator trust");
    let mut coordinator = product_test_coordinator();
    let outcome = runner
        .prepare_and_admit(&mut coordinator, fixture.request, fixture.inputs)
        .await
        .expect("product prepare and Agentd admission");
    let AgentdIntelligenceAdmittedOutcomeV1::Ready {
        prepared,
        run_receipt: attached,
    } = outcome
    else {
        panic!("selected real-owner path must be ready");
    };
    assert!(!prepared.envelope.utility_receipt_digest.is_zero());
    assert!(!prepared.dispatch_proposal_digest.is_zero());
    assert!(!prepared.envelope.authority.grants_any());
    assert_eq!(attached.phase, RunPhase::ContextAttached);
    assert_eq!(
        attached.compilation_receipt_digest.as_deref(),
        Some(prepared.envelope.envelope_digest.to_string().as_str())
    );
    let dispatched = coordinator
        .mark_dispatched(
            wall_clock_ms().expect("dispatch clock"),
            &attached.run_id,
            attached.revision,
        )
        .expect("commit dispatch before physical effect");
    assert_eq!(dispatched.phase, RunPhase::Dispatched);

    let ledger_path = temp.path().join("learning-ledger");
    let binding = digest("agentd-intelligence-ledger-binding");
    let file = OpenOptions::new()
        .create_new(true)
        .read(true)
        .write(true)
        .open(&ledger_path)
        .expect("create ledger");
    let mut ledger = DurableLedger::create(file, binding, 16).expect("ledger");
    let decision = runner
        .append_decision(
            &mut ledger,
            Digest32::ZERO,
            &prepared,
            id("episode.agentd"),
            id("intuition.policy"),
        )
        .expect("decision append");
    assert_eq!(decision.disposition, AppendDisposition::Appended);

    let outcome = runner
        .append_outcome(
            &mut ledger,
            decision.chain_digest,
            &prepared,
            id("outcome-record.agentd"),
            id("outcome.agentd"),
            id("episode.agentd"),
            id("observer.independent"),
            FixedQ32::ONE,
            OutcomeFinality::Terminal,
            digest("terminal-observation"),
        )
        .expect("outcome append");
    assert_eq!(outcome.disposition, AppendDisposition::Appended);
    let terminal = coordinator
        .observe_terminal(
            &dispatched.run_id,
            dispatched.revision,
            RunPhase::Succeeded,
            /*terminal_observed*/ true,
        )
        .expect("commit independently observed terminal");
    assert_eq!(terminal.phase, RunPhase::Succeeded);
    assert!(terminal.terminal_observed);
    assert_eq!(
        terminal.compilation_receipt_digest.as_deref(),
        Some(prepared.envelope.envelope_digest.to_string().as_str())
    );
    assert_eq!(ledger.records().expect("records").len(), 2);
    assert!(matches!(
        ledger.records().expect("records")[0].event,
        LedgerEvent::Decision(_)
    ));
    assert!(matches!(
        ledger.records().expect("records")[1].event,
        LedgerEvent::Outcome(_)
    ));

    drop(ledger);
    let file = OpenOptions::new()
        .read(true)
        .write(true)
        .open(&ledger_path)
        .expect("reopen ledger");
    let mut recovered = DurableLedger::recover(
        file,
        binding,
        16,
        LedgerRecovery::Acknowledged(LedgerAnchor {
            sequence: 2,
            chain_digest: outcome.chain_digest,
        }),
    )
    .expect("recover");
    assert_eq!(recovered.records().expect("recovered records").len(), 2);

    let replay = runner
        .append_outcome(
            &mut recovered,
            decision.chain_digest,
            &prepared,
            id("outcome-record.agentd"),
            id("outcome.agentd"),
            id("episode.agentd"),
            id("observer.independent"),
            FixedQ32::ONE,
            OutcomeFinality::Terminal,
            digest("terminal-observation"),
        )
        .expect("exact outcome retry");
    assert_eq!(replay.disposition, AppendDisposition::IdempotentReplay);
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn unsigned_currentness_substitution_fails_before_owner_use() {
    let fixture = fixture();
    let temp = tempfile::tempdir().expect("tempdir");
    let authority = temp.path().join("intelligence-authority.json");
    write_authority_file(
        &authority,
        &fixture.owners,
        fixture.request.snapshot.revocation_frontier_digest(),
    );
    let mut value: serde_json::Value =
        serde_json::from_slice(&std::fs::read(&authority).expect("authority bytes"))
            .expect("authority json");
    value["authority_epoch"] = serde_json::json!(12);
    std::fs::write(
        &authority,
        serde_json::to_vec(&value).expect("tampered authority json"),
    )
    .expect("tamper authority");
    let runner =
        AgentdIntelligenceProductRunnerV1::new(authority, authority_verifier()).expect("runner");
    assert!(matches!(
        runner
            .prepare(&product_test_coordinator(), fixture.request, fixture.inputs)
            .await,
        Err(AgentdIntelligenceProductError::Canonical(
            CanonicalIntelligenceError::FreshnessUnavailable(_)
        ))
    ));
}

#[cfg(feature = "qualification-legacy-learning-write")]
#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn final_use_revocation_race_fails_before_decision_publication() {
    let (fixture, evaluation_trust) = signed::signed_fixture();
    let temp = tempfile::tempdir().expect("tempdir");
    let authority = temp.path().join("intelligence-authority.json");
    write_authority_file(
        &authority,
        &fixture.owners,
        fixture.request.snapshot.revocation_frontier_digest(),
    );
    let runner = AgentdIntelligenceProductRunnerV1::new(authority.clone(), authority_verifier())
        .expect("runner")
        .with_evaluation_trust(evaluation_trust)
        .expect("host-root evaluator trust");
    let outcome = runner
        .prepare(&product_test_coordinator(), fixture.request, fixture.inputs)
        .await
        .expect("prepare");
    let AgentdIntelligenceProductOutcomeV1::Ready(prepared) = outcome else {
        panic!("ready");
    };

    write_authority_file(
        &authority,
        &fixture.owners,
        digest("new-revocation-frontier"),
    );

    let file = OpenOptions::new()
        .create_new(true)
        .read(true)
        .write(true)
        .open(temp.path().join("ledger"))
        .expect("create ledger");
    let mut ledger =
        DurableLedger::create(file, digest("binding"), 16).expect("create durable ledger");
    assert!(matches!(
        runner.append_decision(
            &mut ledger,
            Digest32::ZERO,
            &prepared,
            id("episode.agentd"),
            id("intuition.policy"),
        ),
        Err(AgentdIntelligenceLedgerError::Currentness(
            CanonicalIntelligenceError::RevocationFrontierDrift(_)
        ))
    ));
    assert!(ledger.records().expect("records").is_empty());
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn missing_current_owner_fails_before_product_use() {
    let fixture = fixture();
    let temp = tempfile::tempdir().expect("tempdir");
    let authority = temp.path().join("intelligence-authority.json");
    let mut owners = fixture.owners.clone();
    owners.retain(|owner| owner.owner_id.as_str() != "utility.ndu");
    write_authority_file(
        &authority,
        &owners,
        fixture.request.snapshot.revocation_frontier_digest(),
    );
    let runner =
        AgentdIntelligenceProductRunnerV1::new(authority, authority_verifier()).expect("runner");
    assert!(matches!(
        runner
            .prepare(&product_test_coordinator(), fixture.request, fixture.inputs)
            .await,
        Err(AgentdIntelligenceProductError::Canonical(
            CanonicalIntelligenceError::FreshnessUnavailable(_)
        ))
    ));
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn total_budget_timeout_never_creates_a_dispatch_or_ledger_capability() {
    let mut fixture = fixture();
    fixture.request.budget = CanonicalBudgetV1 {
        total_micros: 7,
        objective_micros: 1,
        utility_micros: 1,
        neural_micros: 1,
        prompt_micros: 1,
        intuition_micros: 1,
        context_micros: 1,
        evaluation_micros: 1,
    };
    let temp = tempfile::tempdir().expect("tempdir");
    let authority = temp.path().join("intelligence-authority.json");
    write_authority_file(
        &authority,
        &fixture.owners,
        fixture.request.snapshot.revocation_frontier_digest(),
    );
    let runner =
        AgentdIntelligenceProductRunnerV1::new(authority, authority_verifier()).expect("runner");
    let result = runner
        .prepare(&product_test_coordinator(), fixture.request, fixture.inputs)
        .await;
    assert!(
        matches!(
            result,
            Err(AgentdIntelligenceProductError::TimedOut)
                | Err(AgentdIntelligenceProductError::Canonical(
                    CanonicalIntelligenceError::PortFailure {
                        class: CanonicalPortFailureClassV1::TimedOut,
                        ..
                    }
                ))
        ),
        "either total or owner-local deadline must reject before admission: {result:?}"
    );
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn aborted_owner_work_retains_its_budget_until_computation_finishes() {
    let temp = tempfile::tempdir().expect("tempdir");
    let runner = AgentdIntelligenceProductRunnerV1::new(
        temp.path().join("authority.json"),
        authority_verifier(),
    )
    .expect("runner");
    let mut releases = Vec::new();
    let mut workers = Vec::new();
    for _ in 0..MAX_CANONICAL_OWNER_WORKERS {
        let (started, ready) = tokio::sync::oneshot::channel();
        let (release, finish) = std::sync::mpsc::sync_channel::<()>(1);
        let worker = runner
            .spawn_owner_work(move || {
                started.send(()).expect("announce worker start");
                finish.recv().expect("test releases worker");
            })
            .expect("bounded admission");
        timeout(Duration::from_secs(5), ready)
            .await
            .expect("worker started")
            .expect("start acknowledgement");
        worker.abort();
        releases.push(release);
        workers.push(worker);
    }
    assert_eq!(runner.worker_slots.available_permits(), 0);
    let fixture = fixture();
    let result = runner
        .prepare(&product_test_coordinator(), fixture.request, fixture.inputs)
        .await;
    assert!(matches!(result, Err(AgentdIntelligenceProductError::Busy)));
    for release in releases {
        release.send(()).expect("release real worker");
    }
    for worker in workers {
        timeout(Duration::from_secs(5), worker)
            .await
            .expect("bounded completion")
            .expect("already-running worker completes");
    }
    assert_eq!(
        runner.worker_slots.available_permits(),
        MAX_CANONICAL_OWNER_WORKERS
    );
    let ready = runner
        .spawn_owner_work(|| 7_u32)
        .expect("capacity restored");
    assert_eq!(ready.await.expect("new work completes"), 7);
}

#[path = "intelligence_product_signed_tests.rs"]
mod signed;

#[path = "intelligence_cell_tests.rs"]
mod cell;

#[path = "intelligence_selected_evaluation_tests.rs"]
mod selected_evaluation;

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn canonical_runner_uses_the_durable_running_generation_and_fence() {
    host_path::exercise(host_path::Mode::Cell).await;
}

#[path = "intelligence_host_path_tests.rs"]
mod host_path;

#[path = "intelligence_published_fixture_tests.rs"]
mod published_fixture;
pub(crate) use published_fixture::PreparedPublishedFixture;
pub(crate) use published_fixture::prepare_published_fixture;

pub(crate) fn unprepared_invocation_fixture() -> crate::AgentdIntelligenceInvocationV1 {
    let fixture = fixture();
    crate::AgentdIntelligenceInvocationV1 {
        request: fixture.request,
        inputs: fixture.inputs,
        intuition_product: None,
    }
}

#[tokio::test]
async fn expired_durable_window_precedes_owner_admission() {
    let root = tempfile::tempdir().expect("private authority");
    let runner = AgentdIntelligenceProductRunnerV1::new(
        root.path().join("unused.json"), authority_verifier(),
    ).expect("runner");
    let value = fixture();
    let mut record = run_record(&value, "agent.expired");
    record.admission.deadline_unix_micros = 1;
    assert!(matches!(
        runner.prepare_for_run_start(&record, value.request, value.inputs).await,
        Err(AgentdIntelligenceProductError::TimedOut)
    ));
    assert!(matches!(
        AgentdInvocationBudgetV1::reserve_published(&runner, &record),
        Err(AgentdIntelligenceProductError::TimedOut)
    ));
    assert_eq!(runner.worker_slots.available_permits(), MAX_CANONICAL_OWNER_WORKERS);
}

#[path = "intelligence_published_committed_fixture.rs"]
pub(crate) mod published_committed;
