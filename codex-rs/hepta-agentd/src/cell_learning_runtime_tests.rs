//! Real AuthBus/RunStart + file/witness input capture; policy receipts below are
//! explicit handoff fixtures. This tests binding/capacity, not a live teacher,
//! signed policy qualification, training, independent usefulness or adoption.

use super::*;
use crate::AgentdCellLearningObservationOwnerV1;
use crate::AgentdIntuitionDecisionReceiptV2;
use crate::CellLearningObservationCapacityV1;
use crate::CellLearningSampleUseV1;
use codex_hepta_learning_ledger::AppendDisposition;
use codex_hepta_learning_ledger::AppendReceipt;
use codex_hepta_types::LogicalSequence;
use pretty_assertions::assert_eq;

fn policy_receipt(
    input: &crate::AgentdObservedInvocationInputV1,
    request: &CalibratedDecisionRequestV1,
) -> AgentdIntuitionDecisionReceiptV2 {
    AgentdIntuitionDecisionReceiptV2 {
        decision: AuthenticatedIntuitionDecisionV3 {
            decision: ProductionIntuitionReceiptV1 {
                decision_id: request.decision_id.clone(),
                original_risk_class: request.risk_class,
                matched_risk_rule: CanonicalRiskRuleV1::ElevatedAndHighSlowPath,
                disposition: ProductionDispositionV1::Selected(request.candidates[0].candidate_id.clone()),
                propensities: Vec::new(),
                abstain_probability: ProbabilityQ32::ZERO,
                slow_path_probability: ProbabilityQ32::ZERO,
                profile_digest: digest("fixture-profile"),
                legacy_receipt_digest: digest("fixture-legacy"),
                receipt_digest: digest("fixture-policy"),
                authority: AuthorityPosture::DENY_ALL,
            },
            profile_digest: digest("fixture-profile"),
            scoring_commitment_digest: digest("fixture-scoring"),
            assignment_commitment_digest: digest("fixture-assignment"),
            trust_digest: digest("fixture-trust"),
            completeness_payload_digest: digest("fixture-completeness"),
            profile_qualification_payload_digest: digest("fixture-qualification"),
            runtime_payload_digest: digest("fixture-runtime"),
            authentication_digest: digest("fixture-authentication"),
        },
        host_binding_digest: digest("fixture-host"),
        production_record_id: Some(id(input.expected_decision_record_id())),
        learning: Some(AppendReceipt {
            disposition: AppendDisposition::Appended,
            sequence: LogicalSequence::new(1).unwrap(),
            event_digest: digest("fixture-event"),
            chain_digest: digest("fixture-chain"),
        }),
        service_receipt_digest: digest("fixture-service"),
    }
}

#[tokio::test]
async fn cell_learning_observation_retains_actual_input_and_refuses_rebinding_without_eviction() {
    let fixture = Fixture::with_profile(ServingProfile::Development).await;
    let identity = fixture.state.identity().clone();
    let uses = std::collections::BTreeMap::from([
        (id("run.capture.1"), CellLearningSampleUseV1::Training),
        (id("run.capture.2"), CellLearningSampleUseV1::Retention),
    ]);
    let owner = AgentdCellLearningObservationOwnerV1::new(
        identity.agent_id.clone(), identity.spawn_generation,
        CellLearningObservationCapacityV1 { maximum_records: 1, maximum_input_bytes: 1_048_576 },
    ).unwrap().with_preassigned_uses(uses.clone()).unwrap();
    let objectives = Arc::new(AgentdObjectiveInputOwnerV1::new(
        identity.agent_id.clone(), identity.spawn_generation,
        ObjectiveInputCapacityV1 { maximum_records: 4, maximum_objective_bytes: 1_048_576 },
    ).unwrap());
    let (client, cancellation, task) = attach(&fixture, Arc::clone(&objectives)).await;
    client.objective_start(request(&fixture, /*sequence*/ 1, &["read"])).await.unwrap();
    let source = objectives.get(&id("run.capture.1")).unwrap().unwrap();
    let temp = tempfile::tempdir().unwrap();
    let input_owner = Arc::new(open(temp.path(), &scope(&source)).unwrap());
    assert!(fixture.state.predecision_input_owner.set(Arc::clone(&input_owner)).is_ok());
    let (run, request1) = policy_inputs(&source);
    let input = crate::predecision_input::capture_canonical_input(
        &fixture.state, source.record(), &run, &request1,
    ).await.unwrap().unwrap();
    assert_eq!(input_owner.readback(&source).unwrap(), Some(input.clone()));
    let receipt = policy_receipt(&input, &request1);
    owner.observe(&identity, &run.run_id, input.clone(), &receipt).unwrap();
    owner.observe(&identity, &run.run_id, input.clone(), &receipt).unwrap();
    assert!(owner.observe(&identity, &id("other-run"), input.clone(), &receipt).is_err());
    let mut changed = receipt.clone();
    changed.service_receipt_digest = digest("substituted-receipt");
    assert!(owner.observe(&identity, &run.run_id, input.clone(), &changed).is_err());
    changed = receipt.clone();
    changed.learning = None;
    assert!(owner.observe(&identity, &run.run_id, input.clone(), &changed).is_err());

    client.objective_start(request(&fixture, /*sequence*/ 2, &["read"])).await.unwrap();
    let second = objectives.get(&id("run.capture.2")).unwrap().unwrap();
    let (run2, mut request2) = policy_inputs(&second);
    request2.decision_id = id("second-observed-decision");
    let input2 = input_owner.capture(&identity, &second, &run2, &request2).unwrap();
    let receipt2 = policy_receipt(&input2, &request2);
    owner.observe(&identity, &run2.run_id, input2.clone(), &receipt2).unwrap();
    assert_eq!(owner.capacity_refusals().unwrap(), 1);
    assert!(owner.take(&run2.run_id).unwrap().is_none());
    let observed = owner.take(&run.run_id).unwrap().unwrap();
    assert_eq!((observed.run_id(), observed.input(), observed.policy(), observed.authority()),
        (&run.run_id, &input, &receipt, AuthorityPosture::DENY_ALL));
    assert!(!observed.digest().is_zero());
    assert_eq!(observed.sample_use(), Some(CellLearningSampleUseV1::Training));
    owner.observe(&identity, &run2.run_id, input2.clone(), &receipt2).unwrap();
    let observed2 = owner.take(&run2.run_id).unwrap().unwrap();
    assert_eq!((observed2.input(), observed2.policy()), (&input2, &receipt2));
    assert_ne!(observed.digest(), observed2.digest());
    assert_eq!(observed2.sample_use(), Some(CellLearningSampleUseV1::Retention));
    assert_eq!(observed.plan_digest(), observed2.plan_digest());
    assert!(owner.with_preassigned_uses(uses).is_err());
    cancellation.cancel();
    task.await.unwrap().unwrap();
}
