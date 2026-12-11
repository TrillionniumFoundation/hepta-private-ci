use pretty_assertions::assert_eq;

use super::super::Generation;
use super::super::RoleIndependentEvaluatorDispositionV1;
use super::super::binding_tests::StatefulOwner;
use super::super::tests::definition;
use super::super::tests::digest;
use super::super::tests::id;
use super::super::tests::metric_receipt;
use super::super::tests::profile;
use super::AuthorityPosture;
use super::RoleIndependentEvaluatorReceiptV1;
use super::RoleQualificationErrorV1;
use super::RoleQualificationFaultKindV1;
use super::RoleQualificationHarnessV1;
use super::RoleQualificationPreparedV1;

fn prepared_run() -> (
    RoleQualificationHarnessV1,
    StatefulOwner,
    RoleQualificationPreparedV1,
    RoleIndependentEvaluatorReceiptV1,
) {
    let definition = definition();
    let harness = RoleQualificationHarnessV1::new(definition.clone(), profile()).expect("harness");
    let mut owner = StatefulOwner::new(definition.clone());
    let prepared = harness
        .prepare_independent_evaluation(
            &mut owner,
            digest(/*seed*/ 50),
            &metric_receipt(&definition),
            RoleQualificationFaultKindV1::Rollback,
        )
        .expect("prepared evidence");
    let evaluator = RoleIndependentEvaluatorReceiptV1 {
        cell_id: definition.cell_id,
        generation: definition.generation,
        role: definition.role,
        evaluator_id: id("independent.observer"),
        proposer_id: id("memory-read.proposer"),
        evaluated_receipt_digest: prepared.evidence_digest(),
        disposition: RoleIndependentEvaluatorDispositionV1::InsufficientEvidence,
        evidence_digest: digest(/*seed*/ 52),
        authority: AuthorityPosture::DENY_ALL,
    };
    (harness, owner, prepared, evaluator)
}

#[test]
fn stateful_owner_is_collected_once_before_typed_finalization() {
    let (harness, owner, prepared, evaluator) = prepared_run();
    let evidence_digest = prepared.evidence_digest();
    assert_eq!(owner.calls, [1, 1, 1]);
    let receipt = harness
        .qualify_with_independent_evaluator(prepared, &evaluator)
        .expect("frozen evidence remains valid without another state transition");
    assert_eq!(
        (
            receipt.pre_evaluator_evidence_digest(),
            receipt.evaluator_receipt_digest,
            receipt.authority,
            owner.calls,
        ),
        (
            evidence_digest,
            evaluator.content_digest(),
            AuthorityPosture::DENY_ALL,
            [1, 1, 1],
        ),
    );
}

#[test]
fn finalization_rejects_an_evaluator_for_different_evidence() {
    let (harness, owner, prepared, mut evaluator) = prepared_run();
    evaluator.evaluated_receipt_digest = digest(/*seed*/ 90);
    assert_eq!(
        harness.qualify_with_independent_evaluator(prepared, &evaluator),
        Err(RoleQualificationErrorV1::Binding("evaluated receipt")),
    );
    assert_eq!(owner.calls, [1, 1, 1]);
}

#[test]
fn finalization_rejects_a_different_metric_proposer() {
    let (harness, owner, prepared, mut evaluator) = prepared_run();
    evaluator.proposer_id = id("other.proposer");
    assert_eq!(
        harness.qualify_with_independent_evaluator(prepared, &evaluator),
        Err(RoleQualificationErrorV1::Binding("evaluator proposer")),
    );
    assert_eq!(owner.calls, [1, 1, 1]);
}

#[test]
fn finalization_rejects_a_bundle_from_a_different_definition() {
    let (mut harness, owner, prepared, evaluator) = prepared_run();
    harness.definition.generation = Generation::new(/*value*/ 2).expect("generation");
    assert_eq!(
        harness.qualify_with_independent_evaluator(prepared, &evaluator),
        Err(RoleQualificationErrorV1::Binding("prepared definition")),
    );
    assert_eq!(owner.calls, [1, 1, 1]);
}

#[test]
fn finalization_revalidates_the_current_harness_bindings() {
    let (mut harness, owner, prepared, evaluator) = prepared_run();
    harness.metric_profile.future_window_digest = digest(/*seed*/ 91);
    assert_eq!(
        harness.qualify_with_independent_evaluator(prepared, &evaluator),
        Err(RoleQualificationErrorV1::Binding("metric profile")),
    );
    assert_eq!(owner.calls, [1, 1, 1]);
}

#[test]
fn preparation_rejects_binding_drift_before_any_owner_action() {
    let definition = definition();
    let mut harness =
        RoleQualificationHarnessV1::new(definition.clone(), profile()).expect("harness");
    let mut owner = StatefulOwner::new(definition.clone());
    harness.metric_profile.future_window_digest = digest(/*seed*/ 91);
    let result = harness.prepare_independent_evaluation(
        &mut owner,
        digest(/*seed*/ 50),
        &metric_receipt(&definition),
        RoleQualificationFaultKindV1::Rollback,
    );
    assert_eq!(
        result.err(),
        Some(RoleQualificationErrorV1::Binding("metric profile")),
    );
    assert_eq!(owner.calls, [0, 0, 0]);
}
