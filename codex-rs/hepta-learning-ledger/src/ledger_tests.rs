use crate::PromptDeliveryLineageV1;
use crate::PromptDeliveryObservation;
use codex_hepta_types::PromptDeliveryObservationV1;
use codex_hepta_types::PromptDeliveryRejectReasonV1;
use std::fmt::Debug;

use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::ProbabilityQ32;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;

use super::LearningLedger;
use crate::AppendDisposition;
use crate::AuthenticatedDecisionRecordV2;
use crate::AuthenticatedOutcomeRecordV2;
use crate::AuthenticatedOutcomeTerminality;
use crate::CandidateSetCompleteness;
use crate::CreditAllocationBatchRecordV2;
use crate::CreditAllocationRecordV2;
use crate::CreditAssignment;
use crate::EpisodeDecision;
use crate::LedgerError;
use crate::LedgerEvent;
use crate::OutcomeFinality;
use crate::OutcomeObservation;
use crate::Revocation;
use crate::UnlearningLineageEventV1;

fn must<T, E: Debug>(result: Result<T, E>) -> T {
    match result {
        Ok(value) => value,
        Err(error) => panic!("unexpected error: {error:?}"),
    }
}

fn must_err<T: Debug, E>(result: Result<T, E>) -> E {
    match result {
        Err(error) => error,
        Ok(value) => panic!("expected error, received value: {value:?}"),
    }
}

fn id(value: &str) -> StableId {
    must(StableId::new(value))
}

fn decision() -> EpisodeDecision {
    EpisodeDecision {
        record_id: id("record-decision-1"),
        episode_id: id("episode-1"),
        objective_digest: Digest32::of_bytes(b"objective"),
        policy_id: id("policy-a"),
        candidate_ids: vec![id("candidate-b"), id("abstain"), id("candidate-a")],
        selected_candidate_id: id("candidate-a"),
        selected_propensity: must(ProbabilityQ32::from_raw(1_u64 << 31)),
        completeness: CandidateSetCompleteness::Complete,
        support_digest: Digest32::of_bytes(b"candidate-set"),
    }
}

fn outcome() -> OutcomeObservation {
    OutcomeObservation {
        record_id: id("record-outcome-1"),
        outcome_id: id("outcome-1"),
        episode_id: id("episode-1"),
        observer_id: id("independent-observer"),
        value: FixedQ32::ONE,
        finality: OutcomeFinality::Terminal,
        support_digest: Digest32::of_bytes(b"outcome-support"),
    }
}

fn credit() -> CreditAssignment {
    CreditAssignment {
        record_id: id("record-credit-1"),
        credit_id: id("credit-1"),
        episode_id: id("episode-1"),
        outcome_id: id("outcome-1"),
        target_artifact_id: id("artifact-a"),
        allocator_id: id("credit-evaluator"),
        credit: FixedQ32::ONE,
        support_digest: Digest32::of_bytes(b"credit-support"),
    }
}

#[test]
fn append_is_deterministic_and_idempotent() {
    let event = LedgerEvent::Decision(decision());
    let mut first = LearningLedger::new();
    let first_receipt = must(first.append(event.clone()));
    let replay = must(first.append(event.clone()));
    let mut second = LearningLedger::new();
    let second_receipt = must(second.append(event));

    assert_eq!(first_receipt, second_receipt);
    assert_eq!(replay.disposition, AppendDisposition::IdempotentReplay);
    assert_eq!(first.snapshot(), second.snapshot());
}

#[test]
fn evaluated_policy_cannot_label_its_own_outcome() {
    let mut ledger = LearningLedger::new();
    must(ledger.append(LedgerEvent::Decision(decision())));
    let mut self_labeled = outcome();
    self_labeled.observer_id = id("policy-a");

    let error = must_err(ledger.append(LedgerEvent::Outcome(self_labeled)));

    assert_eq!(error, LedgerError::PolicySelfLabelsOutcome);
}

#[test]
fn incomplete_or_duplicate_candidate_sets_fail_closed() {
    let mut incomplete = decision();
    incomplete.completeness = CandidateSetCompleteness::Incomplete;
    let mut ledger = LearningLedger::new();
    assert_eq!(
        must_err(ledger.append(LedgerEvent::Decision(incomplete))),
        LedgerError::IncompleteCandidateSet
    );

    let mut duplicate = decision();
    duplicate.candidate_ids.push(id("candidate-a"));
    assert_eq!(
        must_err(ledger.append(LedgerEvent::Decision(duplicate))),
        LedgerError::DuplicateCandidate("candidate-a".to_owned())
    );
}

#[test]
fn credit_cannot_be_double_counted() {
    let mut ledger = LearningLedger::new();
    must(ledger.append(LedgerEvent::Decision(decision())));
    must(ledger.append(LedgerEvent::Outcome(outcome())));
    must(ledger.append(LedgerEvent::Credit(credit())));
    let mut duplicate = credit();
    duplicate.record_id = id("record-credit-2");
    duplicate.credit_id = id("credit-2");

    assert_eq!(
        must_err(ledger.append(LedgerEvent::Credit(duplicate))),
        LedgerError::CreditAlreadyAssigned
    );
}

#[test]
fn revocation_removes_descendants_and_snapshot_restore_does_not_resurrect() {
    let mut ledger = LearningLedger::new();
    must(ledger.append(LedgerEvent::Decision(decision())));
    must(ledger.append(LedgerEvent::Outcome(outcome())));
    must(ledger.append(LedgerEvent::Credit(credit())));
    must(ledger.append(LedgerEvent::Revocation(Revocation {
        record_id: id("record-revocation-1"),
        target_record_id: id("record-decision-1"),
        authority_id: id("deletion-authority"),
        reason_digest: Digest32::of_bytes(b"delete"),
    })));

    let active_ids: Vec<_> = ledger
        .active_records()
        .iter()
        .map(|record| record.event.record_id().to_string())
        .collect();
    assert_eq!(active_ids, vec!["record-revocation-1"]);

    let restored = must(LearningLedger::from_snapshot(ledger.snapshot()));
    assert_eq!(restored.active_records().len(), 1);
    assert_eq!(restored.snapshot(), ledger.snapshot());
}

#[test]
fn outcome_and_credit_cannot_attach_to_revoked_ancestors() {
    let mut ledger = LearningLedger::new();
    must(ledger.append(LedgerEvent::Decision(decision())));
    must(ledger.append(LedgerEvent::Revocation(Revocation {
        record_id: id("record-revocation-1"),
        target_record_id: id("record-decision-1"),
        authority_id: id("deletion-authority"),
        reason_digest: Digest32::of_bytes(b"delete"),
    })));

    assert_eq!(
        must_err(ledger.append(LedgerEvent::Outcome(outcome()))),
        LedgerError::EpisodeRevoked("episode-1".to_owned())
    );
}

#[test]
fn zero_propensity_and_missing_abstain_fail_closed() {
    let mut zero = decision();
    zero.selected_propensity = ProbabilityQ32::ZERO;
    let mut ledger = LearningLedger::new();
    assert_eq!(
        must_err(ledger.append(LedgerEvent::Decision(zero))),
        LedgerError::ZeroSelectedPropensity
    );

    let mut missing = decision();
    missing
        .candidate_ids
        .retain(|candidate| candidate.as_str() != "abstain");
    assert_eq!(
        must_err(ledger.append(LedgerEvent::Decision(missing))),
        LedgerError::MissingAbstainCandidate
    );
}

#[test]
fn tampered_snapshot_chain_is_rejected() {
    let mut ledger = LearningLedger::new();
    must(ledger.append(LedgerEvent::Decision(decision())));
    let mut snapshot = ledger.snapshot();
    snapshot.records[0].chain_digest = Digest32::of_bytes(b"tampered");

    assert_eq!(
        must_err(LearningLedger::from_snapshot(snapshot)),
        LedgerError::SnapshotRecordMismatch(1)
    );
}

fn authenticated_decision() -> AuthenticatedDecisionRecordV2 {
    AuthenticatedDecisionRecordV2 {
        record_id: id("record-auth-decision-1"),
        episode_id: id("episode-1"),
        run_snapshot_digest: Digest32::of_bytes(b"run-snapshot"),
        objective_digest: Digest32::of_bytes(b"objective"),
        policy_digest: Digest32::of_bytes(b"policy"),
        generator_id: id("generator"),
        generator_controller_id: id("generator-controller"),
        generator_credential_chain_digest: Digest32::of_bytes(b"generator-credential"),
        generator_signing_key_digest: Digest32::of_bytes(b"generator-key"),
        generator_scope_digest: Digest32::of_bytes(b"learning-scope"),
        generator_authority_epoch: 7,
        candidate_ids: vec![id("action"), id("abstain")],
        selected_candidate_id: id("action"),
        selected_propensity: ProbabilityQ32::ONE,
        candidate_completeness_digest: Digest32::of_bytes(b"candidate-completeness"),
        support_digest: Digest32::of_bytes(b"decision-support-v2"),
        authentication_digest: Digest32::of_bytes(b"signed-generator-evidence"),
    }
}

fn authenticated_outcome(
    record: &str,
    outcome_id: &str,
    predecessor: Option<&str>,
    value: i64,
) -> AuthenticatedOutcomeRecordV2 {
    AuthenticatedOutcomeRecordV2 {
        record_id: id(record),
        outcome_id: id(outcome_id),
        episode_id: id("episode-1"),
        observer_id: id("independent-observer"),
        observer_controller_id: id("observer-controller"),
        observer_credential_chain_digest: Digest32::of_bytes(b"observer-credential"),
        observer_signing_key_digest: Digest32::of_bytes(b"observer-key"),
        observer_scope_digest: Digest32::of_bytes(b"learning-scope"),
        observer_authority_epoch: 7,
        observed_at: Some(40),
        value: Some(FixedQ32::from_raw(value)),
        unit_profile_digest: Digest32::of_bytes(b"reward-unit"),
        support_digest: Digest32::of_bytes(b"outcome-evidence"),
        latest_observable_at: 45,
        expected_delay_profile_digest: Digest32::of_bytes(b"delay-profile"),
        terminality: AuthenticatedOutcomeTerminality::Terminal,
        censoring_reason: None,
        correction_predecessor: predecessor.map(id),
        finalized_at: Some(46),
        authentication_digest: Digest32::of_bytes(b"signed-observer-evidence"),
    }
}

fn atomic_credit_batch(outcome_id: &str, terminal: i64) -> CreditAllocationBatchRecordV2 {
    CreditAllocationBatchRecordV2 {
        record_id: id("record-credit-batch-1"),
        batch_id: id("credit-batch-1"),
        episode_id: id("episode-1"),
        outcome_id: id(outcome_id),
        allocator_id: id("independent-allocator"),
        allocator_controller_id: id("allocator-controller"),
        allocator_credential_chain_digest: Digest32::of_bytes(b"allocator-credential"),
        allocator_signing_key_digest: Digest32::of_bytes(b"allocator-key"),
        allocator_scope_digest: Digest32::of_bytes(b"learning-scope"),
        allocator_authority_epoch: 7,
        terminal_outcome: FixedQ32::from_raw(terminal),
        allocations: vec![
            CreditAllocationRecordV2 {
                target_artifact_id: id("artifact-b"),
                credit: FixedQ32::from_raw(50),
            },
            CreditAllocationRecordV2 {
                target_artifact_id: id("artifact-a"),
                credit: FixedQ32::from_raw(60),
            },
        ],
        conservation_residual: FixedQ32::from_raw(terminal - 110),
        support_digest: Digest32::of_bytes(b"credit-support-v2"),
        authentication_digest: Digest32::of_bytes(b"signed-credit-evidence"),
    }
}

#[test]
fn authenticated_corrections_form_one_linear_head_without_forks() {
    let mut ledger = LearningLedger::new();
    must(ledger.append(LedgerEvent::AuthenticatedDecisionV2(
        authenticated_decision(),
    )));
    must(
        ledger.append(LedgerEvent::AuthenticatedOutcomeV2(authenticated_outcome(
            "record-auth-outcome-1",
            "auth-outcome-1",
            None,
            100,
        ))),
    );
    must(
        ledger.append(LedgerEvent::AuthenticatedOutcomeV2(authenticated_outcome(
            "record-auth-outcome-2",
            "auth-outcome-2",
            Some("auth-outcome-1"),
            120,
        ))),
    );

    let active_ids: Vec<_> = ledger
        .active_records()
        .iter()
        .map(|record| record.event.record_id().to_string())
        .collect();
    assert_eq!(
        active_ids,
        vec!["record-auth-decision-1", "record-auth-outcome-2"]
    );

    let fork = authenticated_outcome(
        "record-auth-outcome-fork",
        "auth-outcome-fork",
        Some("auth-outcome-1"),
        130,
    );
    assert_eq!(
        must_err(ledger.append(LedgerEvent::AuthenticatedOutcomeV2(fork))),
        LedgerError::OutcomePredecessorNotHead("auth-outcome-1".to_owned())
    );
}

#[test]
fn atomic_credit_batch_enforces_terminal_value_and_conservation() {
    let mut ledger = LearningLedger::new();
    must(ledger.append(LedgerEvent::AuthenticatedDecisionV2(
        authenticated_decision(),
    )));
    must(
        ledger.append(LedgerEvent::AuthenticatedOutcomeV2(authenticated_outcome(
            "record-auth-outcome-1",
            "auth-outcome-1",
            None,
            120,
        ))),
    );

    let receipt = must(
        ledger.append(LedgerEvent::CreditBatchV2(atomic_credit_batch(
            "auth-outcome-1",
            120,
        ))),
    );
    assert_eq!(receipt.disposition, AppendDisposition::Appended);

    let mut duplicate = atomic_credit_batch("auth-outcome-1", 120);
    duplicate.record_id = id("record-credit-batch-2");
    duplicate.batch_id = id("credit-batch-2");
    assert_eq!(
        must_err(ledger.append(LedgerEvent::CreditBatchV2(duplicate))),
        LedgerError::CreditBatchAlreadyAssigned("auth-outcome-1".to_owned())
    );

    let mut wrong = LearningLedger::new();
    must(wrong.append(LedgerEvent::AuthenticatedDecisionV2(
        authenticated_decision(),
    )));
    must(
        wrong.append(LedgerEvent::AuthenticatedOutcomeV2(authenticated_outcome(
            "record-auth-outcome-1",
            "auth-outcome-1",
            None,
            120,
        ))),
    );
    let mut nonconserving = atomic_credit_batch("auth-outcome-1", 120);
    nonconserving.conservation_residual = FixedQ32::from_raw(/*raw*/ 9);
    assert_eq!(
        must_err(wrong.append(LedgerEvent::CreditBatchV2(nonconserving))),
        LedgerError::CreditConservation
    );
}

#[test]
fn explicit_unlearning_lineage_revokes_source_and_derived_credit() {
    let mut ledger = LearningLedger::new();
    must(ledger.append(LedgerEvent::AuthenticatedDecisionV2(
        authenticated_decision(),
    )));
    must(
        ledger.append(LedgerEvent::AuthenticatedOutcomeV2(authenticated_outcome(
            "record-auth-outcome-1",
            "auth-outcome-1",
            None,
            120,
        ))),
    );
    must(
        ledger.append(LedgerEvent::CreditBatchV2(atomic_credit_batch(
            "auth-outcome-1",
            120,
        ))),
    );
    let source_event_digest = match ledger
        .records()
        .iter()
        .find(|record| record.event.record_id() == &id("record-auth-outcome-1"))
    {
        Some(value) => value,
        None => panic!("source record"),
    }
    .event_digest;

    let wrong = UnlearningLineageEventV1 {
        record_id: id("record-unlearning-wrong"),
        lineage_id: id("unlearning-wrong"),
        source_record_id: id("record-auth-outcome-1"),
        source_event_digest: Digest32::of_bytes(b"wrong-source-event"),
        dataset_snapshot_id: id("dataset-1"),
        dataset_digest: Digest32::of_bytes(b"dataset-1-digest"),
        artifact_id: id("artifact-a"),
        authority_id: id("privacy-owner"),
        reason_digest: Digest32::of_bytes(b"withdrawal"),
        authentication_digest: Digest32::of_bytes(b"signed-unlearning-authority"),
    };
    assert_eq!(
        must_err(ledger.append(LedgerEvent::UnlearningLineageV1(wrong))),
        LedgerError::UnlearningSourceDigestMismatch
    );

    must(
        ledger.append(LedgerEvent::UnlearningLineageV1(UnlearningLineageEventV1 {
            record_id: id("record-unlearning-1"),
            lineage_id: id("unlearning-1"),
            source_record_id: id("record-auth-outcome-1"),
            source_event_digest,
            dataset_snapshot_id: id("dataset-1"),
            dataset_digest: Digest32::of_bytes(b"dataset-1-digest"),
            artifact_id: id("artifact-a"),
            authority_id: id("privacy-owner"),
            reason_digest: Digest32::of_bytes(b"withdrawal"),
            authentication_digest: Digest32::of_bytes(b"signed-unlearning-authority"),
        })),
    );

    let active_ids: Vec<_> = ledger
        .active_records()
        .iter()
        .map(|record| record.event.record_id().to_string())
        .collect();
    assert_eq!(
        active_ids,
        vec!["record-auth-decision-1", "record-unlearning-1"]
    );

    let restored = must(LearningLedger::from_snapshot(ledger.snapshot()));
    assert_eq!(restored.active_records().len(), 2);
}

#[test]
fn authenticated_outcome_rejects_legacy_decision_ancestry() {
    let mut ledger = LearningLedger::new();
    must(ledger.append(LedgerEvent::Decision(decision())));

    assert_eq!(
        must_err(
            ledger.append(LedgerEvent::AuthenticatedOutcomeV2(authenticated_outcome(
                "record-auth-outcome-legacy",
                "auth-outcome-legacy",
                None,
                120,
            ),))
        ),
        LedgerError::AuthenticatedDecisionRequired("episode-1".to_owned())
    );
}

#[test]
fn atomic_credit_rejects_legacy_outcome_and_credential_or_key_reuse() {
    let mut legacy_outcome = LearningLedger::new();
    must(legacy_outcome.append(LedgerEvent::AuthenticatedDecisionV2(
        authenticated_decision(),
    )));
    must(legacy_outcome.append(LedgerEvent::Outcome(outcome())));
    let mut batch = atomic_credit_batch("outcome-1", FixedQ32::ONE.raw());
    batch.terminal_outcome = FixedQ32::ONE;
    batch.allocations = vec![CreditAllocationRecordV2 {
        target_artifact_id: id("artifact-a"),
        credit: FixedQ32::ONE,
    }];
    batch.conservation_residual = FixedQ32::ZERO;
    assert_eq!(
        must_err(legacy_outcome.append(LedgerEvent::CreditBatchV2(batch))),
        LedgerError::AuthenticatedOutcomeRequired("outcome-1".to_owned())
    );

    let mut shared_credential = LearningLedger::new();
    must(
        shared_credential.append(LedgerEvent::AuthenticatedDecisionV2(
            authenticated_decision(),
        )),
    );
    must(
        shared_credential.append(LedgerEvent::AuthenticatedOutcomeV2(authenticated_outcome(
            "record-auth-outcome-credential",
            "auth-outcome-credential",
            None,
            120,
        ))),
    );
    let mut credential_batch = atomic_credit_batch("auth-outcome-credential", 120);
    credential_batch.allocator_credential_chain_digest =
        Digest32::of_bytes(b"generator-credential");
    assert_eq!(
        must_err(shared_credential.append(LedgerEvent::CreditBatchV2(credential_batch))),
        LedgerError::CreditAllocatorNotIndependent
    );

    let mut shared_key = LearningLedger::new();
    must(shared_key.append(LedgerEvent::AuthenticatedDecisionV2(
        authenticated_decision(),
    )));
    must(
        shared_key.append(LedgerEvent::AuthenticatedOutcomeV2(authenticated_outcome(
            "record-auth-outcome-key",
            "auth-outcome-key",
            None,
            120,
        ))),
    );
    let mut key_batch = atomic_credit_batch("auth-outcome-key", 120);
    key_batch.allocator_signing_key_digest = Digest32::of_bytes(b"observer-key");
    assert_eq!(
        must_err(shared_key.append(LedgerEvent::CreditBatchV2(key_batch))),
        LedgerError::CreditAllocatorNotIndependent
    );
}

fn prompt_delivery() -> PromptDeliveryObservation {
    PromptDeliveryObservation {
        record_id: id("record-delivery-1"),
        episode_id: id("episode-1"),
        compilation_id: id("compilation-1"),
        observer_id: id("runtime-observer"),
        portfolio_receipt_digest: Digest32::of_bytes(b"portfolio-receipt"),
        provider_request_digest: Digest32::of_bytes(b"provider-request"),
        delivered: true,
        rejected_reason_digest: None,
        observed_token_positions_digest: Some(Digest32::of_bytes(b"token-positions")),
        truncation_observed: false,
        context_delivery_observation_digest: Digest32::of_bytes(b"context-delivery"),
        support_digest: Digest32::of_bytes(b"delivery-support"),
    }
}

#[test]
fn prompt_delivery_requires_live_episode_and_independent_runtime_observer() {
    let mut ledger = LearningLedger::new();
    assert_eq!(
        must_err(ledger.append(LedgerEvent::PromptDelivery(prompt_delivery()))),
        LedgerError::EpisodeNotFound("episode-1".to_owned())
    );

    must(ledger.append(LedgerEvent::Decision(decision())));
    let mut self_observed = prompt_delivery();
    self_observed.observer_id = id("policy-a");
    assert_eq!(
        must_err(ledger.append(LedgerEvent::PromptDelivery(self_observed))),
        LedgerError::PolicySelfObservesDelivery
    );

    must(ledger.append(LedgerEvent::PromptDelivery(prompt_delivery())));
    let mut duplicate = prompt_delivery();
    duplicate.record_id = id("record-delivery-2");
    assert_eq!(
        must_err(ledger.append(LedgerEvent::PromptDelivery(duplicate))),
        LedgerError::DeliveryAlreadyExists("episode-1".to_owned())
    );
}

#[test]
fn revoked_decision_logically_removes_prompt_delivery_lineage() {
    let mut ledger = LearningLedger::new();
    must(ledger.append(LedgerEvent::Decision(decision())));
    must(ledger.append(LedgerEvent::PromptDelivery(prompt_delivery())));
    must(ledger.append(LedgerEvent::Revocation(Revocation {
        record_id: id("record-revocation-delivery"),
        target_record_id: id("record-decision-1"),
        authority_id: id("deletion-authority"),
        reason_digest: Digest32::of_bytes(b"delete"),
    })));

    let active_ids = ledger
        .active_records()
        .iter()
        .map(|record| record.event.record_id().to_string())
        .collect::<Vec<_>>();
    assert_eq!(active_ids, vec!["record-revocation-delivery"]);
    let restored = must(LearningLedger::from_snapshot(ledger.snapshot()));
    assert_eq!(restored.active_records().len(), 1);
}

fn runtime_prompt_delivery() -> PromptDeliveryObservationV1 {
    PromptDeliveryObservationV1 {
        compilation_id: id("compilation:runtime"),
        provider_request_digest: Digest32::of_bytes(b"runtime-provider-request"),
        delivered: true,
        rejected_reason: None,
        observed_token_positions: Some(vec![2, 4, 8]),
        truncation_observed: false,
    }
}

fn runtime_prompt_lineage() -> PromptDeliveryLineageV1 {
    PromptDeliveryLineageV1 {
        record_id: id("record-runtime-delivery"),
        episode_id: id("episode-1"),
        portfolio_receipt_digest: Digest32::of_bytes(b"portfolio-runtime"),
        support_digest: Digest32::of_bytes(b"runtime-support"),
    }
}

#[test]
fn canonical_runtime_delivery_is_ingested_with_runtime_owned_observer() {
    let mut ledger = LearningLedger::new();
    must(ledger.append(LedgerEvent::Decision(decision())));
    let runtime = runtime_prompt_delivery();
    let expected_observation_digest = must(runtime.semantic_digest());

    must(ledger.append_runtime_prompt_delivery_v1(runtime_prompt_lineage(), runtime.clone()));

    let Some(record) = ledger.records().last() else {
        panic!("delivery record must exist");
    };
    let LedgerEvent::PromptDelivery(delivery) = &record.event else {
        panic!("expected prompt delivery event");
    };
    assert_eq!(delivery.observer_id, id("runtime.codex"));
    assert_eq!(delivery.compilation_id, runtime.compilation_id);
    assert_eq!(
        delivery.provider_request_digest,
        runtime.provider_request_digest
    );
    assert_eq!(
        delivery.context_delivery_observation_digest,
        expected_observation_digest
    );
    assert!(delivery.observed_token_positions_digest.is_some());
}

#[test]
fn invalid_runtime_delivery_contract_cannot_enter_ledger() {
    let mut ledger = LearningLedger::new();
    must(ledger.append(LedgerEvent::Decision(decision())));
    let mut runtime = runtime_prompt_delivery();
    runtime.delivered = false;
    assert_eq!(
        must_err(ledger.append_runtime_prompt_delivery_v1(runtime_prompt_lineage(), runtime,)),
        LedgerError::InvalidDeliveryObservation
    );
}

#[test]
fn rejected_runtime_delivery_preserves_rejection_lineage() {
    let mut ledger = LearningLedger::new();
    must(ledger.append(LedgerEvent::Decision(decision())));
    let runtime = PromptDeliveryObservationV1 {
        compilation_id: id("compilation:runtime-rejected"),
        provider_request_digest: Digest32::of_bytes(b"runtime-provider-rejected"),
        delivered: false,
        rejected_reason: Some(must(PromptDeliveryRejectReasonV1::new(id(
            "provider_rejected",
        )))),
        observed_token_positions: None,
        truncation_observed: false,
    };
    must(ledger.append_runtime_prompt_delivery_v1(runtime_prompt_lineage(), runtime));

    let Some(record) = ledger.records().last() else {
        panic!("delivery record must exist");
    };
    let LedgerEvent::PromptDelivery(delivery) = &record.event else {
        panic!("expected prompt delivery event");
    };
    assert!(delivery.rejected_reason_digest.is_some());
    assert_eq!(delivery.observed_token_positions_digest, None);
}

#[test]
fn indexed_historical_retry_survives_growth_and_snapshot_recovery() {
    let mut ledger = LearningLedger::new();
    let first = decision();
    let original = must(ledger.append(LedgerEvent::Decision(first.clone())));
    for index in 1..4096 {
        let mut next = first.clone();
        next.record_id = id(&format!("record-growth-{index}"));
        next.episode_id = id(&format!("episode-growth-{index}"));
        must(ledger.append(LedgerEvent::Decision(next)));
    }
    let before = ledger.snapshot();
    let replay = must(ledger.append(LedgerEvent::Decision(first.clone())));
    assert_eq!(replay.disposition, AppendDisposition::IdempotentReplay);
    assert_eq!(replay.chain_digest, original.chain_digest);
    assert_eq!(ledger.snapshot(), before);
    let mut recovered = must(LearningLedger::from_snapshot(before.clone()));
    let replay = must(recovered.append(LedgerEvent::Decision(first.clone())));
    assert_eq!(replay.disposition, AppendDisposition::IdempotentReplay);
    assert_eq!(replay.chain_digest, original.chain_digest);
    let mut conflicting = first;
    conflicting.policy_id = id("changed-policy");
    assert!(matches!(
        recovered.append(LedgerEvent::Decision(conflicting)),
        Err(LedgerError::IdentityConflict(_))
    ));
    assert_eq!(recovered.snapshot(), before);
}

#[test]
fn indexed_active_reads_match_scan_after_growth_revocation_and_replay() {
    let mut ledger = LearningLedger::new();
    for index in 0..1024 {
        let mut record = authenticated_decision();
        record.record_id = id(&format!("lookup-record-{index}"));
        record.episode_id = id(&format!("lookup-episode-{index}"));
        must(ledger.append(LedgerEvent::AuthenticatedDecisionV2(record)));
    }
    for index in [0, 511, 1023] {
        must(ledger.append(LedgerEvent::Revocation(Revocation {
            record_id: id(&format!("lookup-revoke-{index}")),
            target_record_id: id(&format!("lookup-record-{index}")),
            authority_id: id("deletion-authority"),
            reason_digest: Digest32::of_bytes(b"indexed source deletion"),
        })));
    }
    let restored = must(LearningLedger::from_snapshot(ledger.snapshot()));
    for current in [&ledger, &restored] {
        let active = current.active_records();
        for index in [0, 1, 127, 511, 512, 1022, 1023, 1024] {
            let record_id = id(&format!("lookup-record-{index}"));
            let episode_id = id(&format!("lookup-episode-{index}"));
            let expected = active
                .iter()
                .copied()
                .find(|record| record.event.record_id() == &record_id);
            assert_eq!(must(current.active_record_by_id(&record_id)), expected);
            let expected_decision = expected.and_then(|record| match &record.event {
                LedgerEvent::AuthenticatedDecisionV2(value) => Some(value),
                _ => None,
            });
            assert_eq!(
                must(current.active_authenticated_decision(&episode_id)),
                expected_decision
            );
        }
    }
    // A legacy fact is not promoted to an authenticated V2 decision by an index.
    let mut legacy = LearningLedger::new();
    must(legacy.append(LedgerEvent::Decision(decision())));
    assert!(must(legacy.active_authenticated_decision(&id("episode-1"))).is_none());
}

fn retrieval_assignment_for_normalization(count: usize) -> crate::RetrievalAssignmentFact {
    let mut enumerated_candidate_digests = (0..count)
        .map(|index| Digest32::of_bytes(&must(u32::try_from(index)).to_be_bytes()))
        .collect::<Vec<_>>();
    enumerated_candidate_digests.sort_unstable();
    let legal_candidate_indices = (0..must(u32::try_from(count))).collect::<Vec<_>>();
    let selected_candidate_indices = legal_candidate_indices
        .iter()
        .take(super::MAX_RETRIEVAL_SELECTED)
        .copied()
        .collect::<Vec<_>>();
    crate::RetrievalAssignmentFact {
        record_id: id("record-retrieval-normalization"),
        episode_id: id("episode-retrieval-normalization"),
        cue_digest: Digest32::of_bytes(b"cue"),
        policy_digest: Digest32::of_bytes(b"retrieval-policy"),
        source_completeness_digest: Digest32::of_bytes(b"source-completeness"),
        candidate_union_digest: Digest32::of_bytes(b"candidate-union"),
        recall_packet_digest: Digest32::of_bytes(b"recall-packet"),
        enumerated_candidate_digests,
        legal_candidate_indices,
        delivered_candidate_indices: selected_candidate_indices.clone(),
        selected_candidate_indices,
        context_exposed: true,
        published_context_digest: Some(Digest32::of_bytes(b"published-context")),
        omitted_by_policy_limits: 0,
        assignment_propensity: ProbabilityQ32::ONE,
        downstream_policy_digest: Some(Digest32::of_bytes(b"downstream-policy")),
        delivery_propensity: ProbabilityQ32::ONE,
        completeness: CandidateSetCompleteness::Complete,
        support_digest: Digest32::of_bytes(b"retrieval-support"),
    }
}

fn assert_retrieval_index_cap_precedes_normalization(
    select_indices: fn(&mut crate::RetrievalAssignmentFact) -> &mut Vec<u32>,
    cap: usize,
) {
    // Both an otherwise in-range repeated index and an invalid first index
    // must hit the count gate before remapping, sorting or duplicate checks.
    for first_index in [0, u32::MAX] {
        let mut fact = retrieval_assignment_for_normalization(/*count*/ 3);
        fact.enumerated_candidate_digests.reverse();
        *select_indices(&mut fact) = vec![first_index; cap + 1];
        let mut event = LedgerEvent::RetrievalAssignment(fact);
        let original = event.clone();

        assert_eq!(
            super::normalize_event(&mut event),
            Err(LedgerError::RetrievalCandidateLimitExceeded)
        );
        assert_eq!(event, original);

        let mut ledger = LearningLedger::new();
        let before = ledger.snapshot();
        assert_eq!(
            ledger.append(event),
            Err(LedgerError::RetrievalCandidateLimitExceeded)
        );
        assert_eq!(ledger.snapshot(), before);
    }
}

#[test]
fn retrieval_legal_index_cap_precedes_normalization() {
    assert_retrieval_index_cap_precedes_normalization(
        |fact| &mut fact.legal_candidate_indices,
        super::MAX_RETRIEVAL_CANDIDATES,
    );
}

#[test]
fn retrieval_selected_index_cap_precedes_normalization() {
    assert_retrieval_index_cap_precedes_normalization(
        |fact| &mut fact.selected_candidate_indices,
        super::MAX_RETRIEVAL_SELECTED,
    );
}

#[test]
fn retrieval_delivered_index_cap_precedes_normalization() {
    assert_retrieval_index_cap_precedes_normalization(
        |fact| &mut fact.delivered_candidate_indices,
        super::MAX_RETRIEVAL_SELECTED,
    );
}

#[test]
fn retrieval_limit_boundary_preserves_canonical_bytes_digest_and_replay() {
    let canonical = LedgerEvent::RetrievalAssignment(retrieval_assignment_for_normalization(
        super::MAX_RETRIEVAL_CANDIDATES,
    ));
    let expected_bytes = super::encode_event(&canonical);
    let expected_digest = super::digest_event(&canonical);
    let mut permuted = canonical.clone();
    let LedgerEvent::RetrievalAssignment(fact) = &mut permuted else {
        panic!("retrieval assignment");
    };
    let last = must(u32::try_from(fact.enumerated_candidate_digests.len() - 1));
    fact.enumerated_candidate_digests.reverse();
    for indices in [
        &mut fact.legal_candidate_indices,
        &mut fact.selected_candidate_indices,
        &mut fact.delivered_candidate_indices,
    ] {
        for index in indices.iter_mut() {
            *index = last - *index;
        }
        indices.reverse();
    }
    let mut normalized = permuted.clone();
    must(super::normalize_event(&mut normalized));
    assert_eq!(normalized, canonical);

    let mut canonical_ledger = LearningLedger::new();
    let expected_receipt = must(canonical_ledger.append(canonical.clone()));
    let mut permuted_ledger = LearningLedger::new();
    let actual_receipt = must(permuted_ledger.append(permuted));
    assert_eq!(actual_receipt, expected_receipt);
    assert_eq!(actual_receipt.event_digest, expected_digest);
    assert_eq!(
        super::encode_event(&permuted_ledger.records()[0].event),
        expected_bytes
    );
    assert_eq!(permuted_ledger.snapshot(), canonical_ledger.snapshot());

    let before_replay = permuted_ledger.snapshot();
    let mut expected_replay = actual_receipt;
    expected_replay.disposition = AppendDisposition::IdempotentReplay;
    assert_eq!(must(permuted_ledger.append(canonical)), expected_replay);
    assert_eq!(permuted_ledger.snapshot(), before_replay);
    let reopened = must(LearningLedger::from_snapshot(before_replay.clone()));
    assert_eq!(reopened.snapshot(), before_replay);
}
