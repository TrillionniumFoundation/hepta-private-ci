//! Exercise mutations of a real signed canonical result at its consuming gates.
//! The RunStart fixture is already-revalidated input, not a signature verifier.

use super::*;
use codex_hepta_intelligence::AdvisoryDecisionV1;
use codex_hepta_learning_ledger::RunStartRecordV1;
use pretty_assertions::assert_eq;

async fn signed_prepared() -> (
    crate::intelligence_authority_test_support::AuthorityDirectory,
    AgentdIntelligenceProductRunnerV1,
    Box<PreparedAgentdIntelligenceRunV1>,
    RunStartRecordV1,
) {
    let (value, trust) = signed::signed_fixture();
    let directory = authority_test_directory().expect("authority directory");
    let path = directory.path().join("authority.json");
    write_authority_file(
        &path,
        &value.owners,
        value.request.snapshot.revocation_frontier_digest(),
    );
    let runner = fixture_runner(path, authority_verifier())
        .expect("runner")
        .with_evaluation_trust(trust)
        .expect("independent evaluator trust");
    let mut record = crate::objective_runtime::test_run_start_record(
        value.request.run_id.as_str(),
        /*sequence*/ 1,
        codex_hepta_learning_ledger::RunStartObjectiveDispositionV1::Compiled,
    );
    record.snapshot.objective_digest = value.request.snapshot.objective_digest();
    record.snapshot.authority_epoch = value.request.snapshot.authority_epoch();
    record.snapshot.generation = value.request.snapshot.body_generation().get();
    let observed = crate::intelligence_run_start::wall_clock_micros().expect("clock");
    record.admission.observed_at_unix_micros = observed;
    record.admission.deadline_unix_micros = observed
        .checked_add(value.request.budget.total_micros)
        .expect("original fixture budget");
    record.authentication.expires_at_ms = record.admission.deadline_unix_micros.div_ceil(1_000);
    let result = runner
        .prepare_for_run_start(&record, value.request, value.inputs)
        .await
        .expect("canonical preparation with signed evaluation");
    let AgentdIntelligenceProductOutcomeV1::Ready(prepared) = result else {
        panic!("expected selected canonical result");
    };
    prepared.validate_integrity().expect("accepted original");
    prepared
        .require_run_start(&record)
        .expect("original provenance");
    (directory, runner, prepared, record)
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn prepared_public_envelope_mutations_cannot_replace_the_canonical_result() {
    let (_directory, _runner, prepared, _record) = signed_prepared().await;
    type Mutation = fn(&mut IntelligenceHostEnvelopeV1);
    let mutations: [(&str, Mutation); 20] = [
        ("run", |e| e.run_id = id("another-run")),
        ("snapshot", |e| {
            e.snapshot_digest = digest("changed-snapshot")
        }),
        ("objective", |e| {
            e.objective_digest = digest("changed-objective")
        }),
        ("candidate set", |e| {
            e.candidate_set_digest = digest("changed-candidates")
        }),
        ("utility", |e| {
            e.utility_receipt_digest = digest("changed-utility")
        }),
        ("neural", |e| {
            e.neural_receipt_digest = digest("changed-neural")
        }),
        ("prompt", |e| {
            e.prompt_receipt_digest = digest("changed-prompt")
        }),
        ("context receipt", |e| {
            e.context_receipt_digest = digest("changed-context")
        }),
        ("context binding", |e| {
            e.context_binding_digest = digest("changed-binding")
        }),
        ("evaluation", |e| {
            e.evaluation_receipt_digest = digest("changed-evaluation")
        }),
        ("trace", |e| e.trace_digest = digest("changed-trace")),
        ("envelope", |e| {
            e.envelope_digest = digest("changed-envelope")
        }),
        ("decision run", |e| {
            e.decision.run_id = id("another-decision-run")
        }),
        ("decision candidates", |e| {
            e.decision.candidate_set_digest = digest("changed-decision-candidates")
        }),
        ("intuition receipt", |e| {
            e.decision.intuition_receipt_digest = digest("changed-intuition")
        }),
        ("decision digest", |e| {
            e.decision.decision_digest = digest("changed-decision")
        }),
        ("selected candidate", |e| {
            e.decision.decision = AdvisoryDecisionV1::Selected {
                candidate_id: id("unprepared-candidate"),
                propensity: ProbabilityQ32::ONE,
            }
        }),
        ("selected propensity", |e| {
            e.decision.decision = AdvisoryDecisionV1::Selected {
                candidate_id: id("action.read"),
                propensity: ProbabilityQ32::ZERO,
            }
        }),
        ("abstention", |e| {
            e.decision.decision = AdvisoryDecisionV1::Abstained
        }),
        ("slow path", |e| {
            e.decision.decision = AdvisoryDecisionV1::SlowPath
        }),
    ];
    let original = prepared.clone();
    for (label, mutate) in mutations {
        let mut changed = prepared.clone();
        mutate(&mut changed.envelope);
        assert_ne!(changed.envelope, original.envelope, "{label}");
        assert!(
            matches!(
                changed.validate_integrity(),
                Err(CanonicalIntelligenceError::SnapshotMismatch)
            ),
            "{label}"
        );
        assert_eq!(prepared, original);
        prepared
            .validate_integrity()
            .expect("independent clone remains valid");
    }
    let mut changed = prepared;
    changed.dispatch_proposal_digest = digest("changed-dispatch");
    assert!(matches!(
        changed.validate_integrity(),
        Err(CanonicalIntelligenceError::InvalidSnapshot(
            "dispatch proposal digest"
        ))
    ));
}

// Independently reconstruct the public host-envelope preimage used by the
// canonical continuation. Rehashing an attacker-controlled DTO is not provenance.
fn rehash_public_envelope(prepared: &mut PreparedAgentdIntelligenceRunV1) {
    let envelope = &mut prepared.envelope;
    let mut bytes = b"hepta.intelligence.host-envelope.v1\0".to_vec();
    let run = envelope.run_id.as_str().as_bytes();
    bytes.extend_from_slice(
        &u32::try_from(run.len())
            .expect("bounded run id")
            .to_be_bytes(),
    );
    bytes.extend_from_slice(run);
    for digest in [
        envelope.snapshot_digest,
        envelope.objective_digest,
        envelope.candidate_set_digest,
        envelope.utility_receipt_digest,
        envelope.neural_receipt_digest,
        envelope.prompt_receipt_digest,
        envelope.decision.decision_digest,
        envelope.context_receipt_digest,
        envelope.context_binding_digest,
        envelope.evaluation_receipt_digest,
        envelope.trace_digest,
    ] {
        bytes.extend_from_slice(digest.as_array());
    }
    envelope.envelope_digest = Digest32::of_bytes(&bytes);
    prepared.dispatch_proposal_digest = canonical_dispatch_proposal_digest_v2(
        envelope.envelope_digest,
        prepared.snapshot.revocation_frontier_digest(),
        prepared.canonical_request_digest,
    );
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn prepared_self_consistent_public_rehash_cannot_replace_signed_evaluation() {
    let (_directory, _runner, prepared, _record) = signed_prepared().await;
    let mut changed = prepared.clone();
    rehash_public_envelope(&mut changed);
    assert_eq!(changed, prepared);
    changed.envelope.evaluation_receipt_digest = digest("unsigned-substituted-evaluation");
    rehash_public_envelope(&mut changed);
    assert_ne!(
        changed.envelope.envelope_digest,
        prepared.envelope.envelope_digest
    );
    assert_ne!(
        changed.dispatch_proposal_digest,
        prepared.dispatch_proposal_digest
    );
    assert!(matches!(
        changed.validate_integrity(),
        Err(CanonicalIntelligenceError::SnapshotMismatch)
    ));
    prepared
        .validate_integrity()
        .expect("signed original remains valid");
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn prepared_mutation_is_rejected_before_durable_admission_and_compatibility_output() {
    let (_directory, _runner, prepared, record) = signed_prepared().await;
    let mut changed = prepared.clone();
    changed.envelope.evaluation_receipt_digest = digest("unprepared-evaluation");
    let mut coordinator = product_test_coordinator();
    assert!(matches!(
        changed.admit_revalidated_run_start(&mut coordinator, &record, /*minimum_now_ms*/ 0),
        Err(AgentdIntelligenceProductError::Canonical(
            CanonicalIntelligenceError::SnapshotMismatch
        ))
    ));
    assert_eq!(coordinator.run(record.snapshot.run_id.as_str()), None);
    assert_eq!(coordinator.active_run_count(), 0);
    let run_receipt = prepared
        .admit_revalidated_run_start(&mut coordinator, &record, /*minimum_now_ms*/ 0)
        .expect("unchanged original admits");
    assert_eq!(run_receipt.phase, crate::RunPhase::ContextAttached);
    let rejected = crate::intuition_policy_service::finish_canonical_admission(
        Ok(AgentdIntelligenceAdmittedOutcomeV1::Ready {
            prepared: changed,
            run_receipt: run_receipt.clone(),
        }),
        /*policy_receipt*/ None,
    );
    assert!(matches!(rejected, Err(crate::AgentdError::Protocol(code))
        if code == "agentd.intuition.service.admitted_binding_mismatch"));
    let accepted = crate::intuition_policy_service::finish_canonical_admission(
        Ok(AgentdIntelligenceAdmittedOutcomeV1::Ready {
            prepared,
            run_receipt,
        }),
        /*policy_receipt*/ None,
    )
    .expect("unchanged compatibility result");
    assert_eq!(accepted.disposition(), "canonical_ready");
    assert_eq!(accepted.policy_receipt(), None);
    assert_eq!(accepted.binding_digest(), None);
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn prepared_integrity_preserves_original_provenance_then_budget_error_order() {
    let (_directory, _runner, prepared, record) = signed_prepared().await;
    let mut changed = prepared.clone();
    changed.envelope.evaluation_receipt_digest = digest("unprepared-evaluation");
    let mut other_record = record.clone();
    other_record.authentication.sequence += 1;
    assert!(matches!(
        changed.require_run_start(&other_record),
        Err(AgentdIntelligenceProductError::Run(
            crate::AgentRunError::MixedSnapshot
        ))
    ));
    changed.run_start_deadline = Some(Instant::now());
    assert!(matches!(
        changed.require_run_start(&record),
        Err(AgentdIntelligenceProductError::TimedOut)
    ));
    assert!(matches!(
        changed.require_run_start(&other_record),
        Err(AgentdIntelligenceProductError::Run(
            crate::AgentRunError::MixedSnapshot
        ))
    ));
    prepared
        .require_run_start(&record)
        .expect("original budget was not changed");
}

#[cfg(feature = "qualification-legacy-learning-write")]
#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn prepared_mutation_cannot_append_a_legacy_decision() {
    let (directory, runner, mut prepared, _record) = signed_prepared().await;
    let file = OpenOptions::new()
        .create_new(true)
        .read(true)
        .write(true)
        .open(directory.path().join("decision-ledger"))
        .expect("new ledger");
    let mut ledger =
        DurableLedger::create(file, digest("decision-ledger"), /*max_records*/ 16).expect("ledger");
    prepared.envelope.evaluation_receipt_digest = digest("unprepared-evaluation");
    assert!(matches!(
        runner.append_decision(
            &mut ledger,
            Digest32::ZERO,
            &prepared,
            id("episode"),
            id("policy"),
        ),
        Err(AgentdIntelligenceLedgerError::Currentness(
            CanonicalIntelligenceError::SnapshotMismatch
        ))
    ));
    assert!(ledger.records().expect("records").is_empty());
}

#[cfg(feature = "qualification-legacy-learning-write")]
#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn prepared_mutation_cannot_append_an_outcome_or_reorder_zero_support_rejection() {
    let (directory, runner, mut prepared, _record) = signed_prepared().await;
    let file = OpenOptions::new()
        .create_new(true)
        .read(true)
        .write(true)
        .open(directory.path().join("outcome-ledger"))
        .expect("new ledger");
    let mut ledger =
        DurableLedger::create(file, digest("outcome-ledger"), /*max_records*/ 16).expect("ledger");
    prepared.envelope.evaluation_receipt_digest = digest("unprepared-evaluation");
    let append = |ledger: &mut DurableLedger, support| {
        runner.append_outcome(
            ledger,
            Digest32::ZERO,
            &prepared,
            id("outcome-record"),
            id("outcome"),
            id("episode"),
            id("observer"),
            FixedQ32::ONE,
            OutcomeFinality::Terminal,
            support,
        )
    };
    assert!(matches!(
        append(&mut ledger, Digest32::ZERO),
        Err(AgentdIntelligenceLedgerError::InvalidOutcome)
    ));
    assert!(matches!(
        append(&mut ledger, digest("observed-outcome")),
        Err(AgentdIntelligenceLedgerError::Currentness(
            CanonicalIntelligenceError::SnapshotMismatch
        ))
    ));
    assert!(ledger.records().expect("records").is_empty());
}
