use codex_hepta_learning_ledger::*;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::ProbabilityQ32;
use crate::DecisionReplayBindingV1;
use crate::SignedDecisionReplayBindingV1;
use crate::decision_replay_binding_payload_v1;
use super::*;

#[path = "shared_terminal_runtime_test_support.rs"]
mod runtime;
#[path = "cell_decision_source_test_support.rs"]
mod support;
use runtime::Fixture;
use runtime::WitnessMode;
use support::{FixtureControl, commit_cell, d, definition, id, input, open_cell, publish_source};

fn draft(source: &SharedExperienceUseV1) -> ProductionDecisionV2 {
    let mut request = runtime::decision("prospective-cell");
    request.support_digest = source_support(source).expect("Memory support");
    // Declared by the fixture Generator; deliberately not inferred from one-hot Cell output.
    request.selected_propensity = ProbabilityQ32::from_raw(1 << 31).expect("declared propensity");
    request
}

fn freeze(fixture: &Fixture, decision: &ProductionDecisionV2, receipt: &AppendReceipt,
    source: &SharedExperienceUseV1) -> (DatasetSnapshotReceiptV3, Vec<SignedDecisionReplayBindingV1>)
{
    fixture.learning.with_writer(|writer| {
        let now = crate::authbus_ingress::now_ms().expect("clock");
        let outcome = AuthenticatedOutcomeV1 {
            record_id: id("cell.outcome.record"), outcome_id: id("cell.outcome"),
            episode_id: decision.episode_id.clone(), observer: fixture.signing.principals[1].clone(),
            observed_at: Some(now - 20), value: Some(FixedQ32::ONE),
            unit_profile_digest: d("native-reward-units"), support_digest: d("actual-observer-source"),
            watermark: OutcomeWatermarkV1 { latest_observable_at: now - 10,
                expected_delay_profile_digest: d("native-delay"), terminality: OutcomeTerminalityV1::Terminal,
                censoring_reason: None, correction_predecessor: None, finalized_at: Some(now - 5) },
        };
        let evidence = fixture.signing.sign(LearningEvidenceRoleV1::Observer, &outcome_signing_payload_v2(&outcome));
        writer.append_outcome(receipt.chain_digest, outcome, &evidence, now).expect("real signed Outcome");
        let plan = DatasetFreezePlanV2 { snapshot_id: id("cell.dataset"),
            objective_digest: d("native-objective"), inclusion_policy_digest: d("declared-terminal-plan") };
        let snapshot = writer.snapshot().expect("current ledger");
        let evidence = fixture.signing.sign(LearningEvidenceRoleV1::Evaluator,
            &dataset_freeze_signing_payload_v2(&snapshot, &plan).expect("freeze bytes"));
        let dataset = writer.freeze_dataset(plan, &evidence, now).expect("original owner freeze");
        let bindings = writer.read_dataset_records(&dataset, now).expect("actual frozen records")
            .into_iter().filter(|r| matches!(r.event, LedgerEvent::AuthenticatedDecisionV2(_))).map(|record| {
                let binding = DecisionReplayBindingV1::for_decision(source, dataset.snapshot.dataset_digest, record)
                    .expect("original Generator relation");
                let evidence = fixture.signing.sign(LearningEvidenceRoleV1::Generator,
                    &decision_replay_binding_payload_v1(&binding).expect("relation bytes"));
                SignedDecisionReplayBindingV1 { binding, evidence }
            }).collect();
        (dataset, bindings)
    }).expect("sole owner lock")
}

#[tokio::test]
async fn new_signed_decision_cold_reads_actual_features_without_journal_mutation_or_reexecution() {
    let fixture = Fixture::new(WitnessMode::Writable).await;
    let mut cell = open_cell(fixture.root.path());
    let mut control = FixtureControl { calls: 0 };
    let (query, receipt) = commit_cell(&mut cell, &mut control, 13);
    let expected = cell.witnessed_admission_history(std::slice::from_ref(&query)).expect("history").admissions.remove(0);
    let content = cell_decision_source_manifest_v1(&mut cell, query, &definition(), &input()).expect("real manifest");
    let (host, source, access) = publish_source(&fixture, content).await;
    let original = draft(&source);
    let prepared = host.prepare_cell_decision_v1(source.policy_id(), &mut cell, &definition(), original.clone())
        .await.expect("current Memory and Cell");
    let mut expected_request = original;
    expected_request.support_digest = decision_support(&source).expect("new support");
    assert_eq!(prepared.decision(), &expected_request);
    let evidence = fixture.signing.sign(LearningEvidenceRoleV1::Generator, &prepared.signing_payload().expect("sign bytes"));
    let append = host.append_cell_decision_v1(prepared, &mut cell, &definition(), &fixture.learning,
        Digest32::ZERO, &evidence).await.expect("original real LedgerWriter append");
    let (dataset, bindings) = freeze(&fixture, &expected_request, &append, &source);
    assert_eq!(bindings[0].binding.source_support_digest, source_support(&source).expect("Memory digest"));
    assert_eq!(bindings[0].binding.decision_support_digest, expected_request.support_digest);
    assert_ne!(bindings[0].binding.source_support_digest, bindings[0].binding.decision_support_digest);
    let ledger_before = fixture.learning.with_writer(|w| w.snapshot()).expect("lock").expect("snapshot");
    drop(cell);
    let paths = [fixture.root.path().join("cell-journal"), fixture.root.path().join("cell-witness")];
    let bytes_before = paths.iter().map(std::fs::read).collect::<Result<Vec<_>, _>>().expect("closed original files");
    let mut cell = open_cell(fixture.root.path());
    // The observation API receives neither the original query nor a prepared in-memory token.
    let actual = host.observe_cell_decision_replay_v1(source.policy_id(), &mut cell, &definition(),
        &fixture.learning, &dataset, &bindings).await.expect("cold Memory manifest and witnessed Cell");
    assert_eq!(actual.cell, expected);
    assert_eq!(actual.cell.checkpoint.receipt, receipt);
    assert_eq!(actual.source, source);
    assert_eq!(actual.decision, ledger_before.records()[0]);
    assert_eq!(control.calls, 1);
    assert_eq!(fixture.learning.with_writer(|w| w.snapshot()).expect("lock").expect("snapshot"), ledger_before);
    fixture.source.revoke_shared_experience(&access, &source).await.expect("real revocation");
    assert!(host.observe_cell_decision_replay_v1(source.policy_id(), &mut cell, &definition(),
        &fixture.learning, &dataset, &bindings).await.is_err());
    drop(cell);
    assert_eq!(paths.iter().map(std::fs::read).collect::<Result<Vec<_>, _>>().expect("read-only files"), bytes_before);
    assert_eq!(control.calls, 1);
}

#[tokio::test]
async fn changed_input_memory_manifest_and_old_support_signature_fail_before_append() {
    let fixture = Fixture::new(WitnessMode::Writable).await;
    let mut cell = open_cell(fixture.root.path());
    let mut control = FixtureControl { calls: 0 };
    let (query, _) = commit_cell(&mut cell, &mut control, 13);
    let mut changed = input(); changed.objective_digest = d("changed objective");
    assert!(cell_decision_source_manifest_v1(&mut cell, query.clone(), &definition(), &changed).is_err());
    let mut oversized = input(); oversized.observation = vec![0; 16 * 1024 + 1];
    assert!(matches!(cell_decision_source_manifest_v1(&mut cell, query.clone(), &definition(), &oversized),
        Err(CellDecisionSourceErrorV1::Binding("manifest input bounds"))));
    let content = cell_decision_source_manifest_v1(&mut cell, query, &definition(), &input()).expect("manifest");
    let (host, source, _) = publish_source(&fixture, content.clone()).await;
    let original = draft(&source);
    let old_signature = fixture.signing.sign(LearningEvidenceRoleV1::Generator,
        &decision_signing_payload_v2(&original).expect("old support bytes"));
    let prepared = host.prepare_cell_decision_v1(source.policy_id(), &mut cell, &definition(), original.clone())
        .await.expect("new prepared bytes");
    let before = fixture.learning.with_writer(|w| w.snapshot()).expect("lock").expect("snapshot");
    assert!(matches!(host.append_cell_decision_v1(prepared, &mut cell, &definition(), &fixture.learning,
        Digest32::ZERO, &old_signature).await, Err(CellDecisionSourceErrorV1::Ledger(_))));
    let mut wrong = original.clone(); wrong.selected_candidate_id = id("abstain");
    assert!(host.prepare_cell_decision_v1(source.policy_id(), &mut cell, &definition(), wrong).await.is_err());
    let mut wrong = original; wrong.support_digest = d("unrelated source");
    assert!(host.prepare_cell_decision_v1(source.policy_id(), &mut cell, &definition(), wrong).await.is_err());
    let mut manifest: Manifest = serde_json::from_str(&content).expect("original format");
    manifest.request = d("not the actual frozen features").to_string();
    let (host, forged_source, _) = publish_source(&fixture, serde_json::to_string(&manifest).expect("changed source bytes")).await;
    assert!(host.prepare_cell_decision_v1(forged_source.policy_id(), &mut cell, &definition(), draft(&forged_source)).await.is_err());
    assert_eq!(fixture.learning.with_writer(|w| w.snapshot()).expect("lock").expect("snapshot"), before);
    assert_eq!(control.calls, 1);
}

#[tokio::test]
async fn late_abstain_keeps_original_spend_and_generator_propensity() {
    let fixture = Fixture::new(WitnessMode::Writable).await;
    let mut cell = open_cell(fixture.root.path());
    let mut control = FixtureControl { calls: 0 };
    let (query, actual) = commit_cell(&mut cell, &mut control, 100);
    assert!(actual.deadline_exceeded);
    assert_eq!(actual.selected_candidate, id("abstain"));
    assert!(actual.cost.model_latency_micros > 0);
    let content = cell_decision_source_manifest_v1(&mut cell, query, &definition(), &input()).expect("late committed source");
    let (host, source, _) = publish_source(&fixture, content).await;
    assert!(host.prepare_cell_decision_v1(source.policy_id(), &mut cell, &definition(), draft(&source)).await.is_err());
    let mut decision = draft(&source); decision.selected_candidate_id = id("abstain");
    let prepared = host.prepare_cell_decision_v1(source.policy_id(), &mut cell, &definition(), decision.clone())
        .await.expect("actual abstain bound");
    assert_eq!(prepared.decision().selected_propensity, decision.selected_propensity);
    let evidence = fixture.signing.sign(LearningEvidenceRoleV1::Generator, &prepared.signing_payload().expect("sign bytes"));
    let original = prepared.decision().clone();
    let append = host.append_cell_decision_v1(prepared, &mut cell, &definition(), &fixture.learning,
        Digest32::ZERO, &evidence).await.expect("abstain Decision");
    let (dataset, bindings) = freeze(&fixture, &original, &append, &source);
    let observed = host.observe_cell_decision_replay_v1(source.policy_id(), &mut cell, &definition(),
        &fixture.learning, &dataset, &bindings).await.expect("actual late receipt");
    assert_eq!(observed.cell.checkpoint.receipt, actual);
    assert_eq!(control.calls, 1);
}

#[tokio::test]
async fn witness_failure_preserves_known_ledger_commit_without_retrying_spent_cell_work() {
    let fixture = Fixture::new(WitnessMode::ReadOnly).await;
    let mut cell = open_cell(fixture.root.path());
    let mut control = FixtureControl { calls: 0 };
    let (query, original_receipt) = commit_cell(&mut cell, &mut control, 13);
    let content = cell_decision_source_manifest_v1(&mut cell, query.clone(), &definition(), &input()).expect("manifest");
    let (host, source, _) = publish_source(&fixture, content).await;
    let prepared = host.prepare_cell_decision_v1(source.policy_id(), &mut cell, &definition(), draft(&source))
        .await.expect("prepare");
    let evidence = fixture.signing.sign(LearningEvidenceRoleV1::Generator, &prepared.signing_payload().expect("sign bytes"));
    let result = host.append_cell_decision_v1(prepared, &mut cell, &definition(), &fixture.learning,
        Digest32::ZERO, &evidence).await;
    let Err(CellDecisionSourceErrorV1::Ledger(ProductionLedgerError::IndeterminateAfterLedgerCommit { receipt, .. })) = result
        else { panic!("real witness failure must retain known commit") };
    assert_eq!(receipt.sequence.get(), 1);
    assert_eq!(fixture.learning.with_writer(|w| w.snapshot()).expect("lock").expect("snapshot").records().len(), 1);
    let history = cell.witnessed_admission_history(&[query]).expect("original Cell history");
    assert_eq!(history.admissions[0].checkpoint.receipt, original_receipt);
    assert_eq!(control.calls, 1);
}

#[tokio::test]
async fn legitimate_old_decision_and_replay_signatures_do_not_attest_a_cell_relation() {
    let fixture = Fixture::new(WitnessMode::Writable).await;
    let mut cell = open_cell(fixture.root.path());
    let mut control = FixtureControl { calls: 0 };
    let (query, _) = commit_cell(&mut cell, &mut control, 13);
    let content = cell_decision_source_manifest_v1(&mut cell, query, &definition(), &input()).expect("manifest");
    let (host, source, _) = publish_source(&fixture, content).await;
    let original = draft(&source);
    let evidence = fixture.signing.sign(LearningEvidenceRoleV1::Generator,
        &decision_signing_payload_v2(&original).expect("legitimate old-domain Decision"));
    let append = fixture.learning.with_writer(|writer| writer.append_decision(Digest32::ZERO,
        original.clone(), &evidence, crate::authbus_ingress::now_ms().expect("clock")))
        .expect("lock").expect("actual original owner");
    let (dataset, bindings) = freeze(&fixture, &original, &append, &source);
    let before = fixture.learning.with_writer(|w| w.snapshot()).expect("lock").expect("snapshot");
    assert!(matches!(host.observe_cell_decision_replay_v1(source.policy_id(), &mut cell, &definition(),
        &fixture.learning, &dataset, &bindings).await,
        Err(CellDecisionSourceErrorV1::Binding("original signed Cell support"))));
    assert_eq!(fixture.learning.with_writer(|w| w.snapshot()).expect("lock").expect("snapshot"), before);
    assert_eq!(control.calls, 1);
}
