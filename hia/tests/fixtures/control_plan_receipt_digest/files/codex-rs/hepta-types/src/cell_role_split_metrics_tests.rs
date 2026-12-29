use super::*;
use crate::CellRoleMetricV1;
use crate::cell_split_tests::split;

fn communication_bindings(
    split: &CellSplitV1,
) -> (
    CellRoleMetricProfileV1,
    CellRoleMetricReceiptV1,
    RoleSplitMetricBindingSetV1,
) {
    let digest = |value: u8| Digest32::of_bytes(&[value]);
    let profile = CellRoleMetricProfileV1::standard_for_role(
        CellRoleV1::Communication,
        digest(1),
        digest(2),
        digest(3),
        digest(4),
    );
    let metrics = profile
        .required_metrics
        .iter()
        .enumerate()
        .map(|(index, kind)| CellRoleMetricV1 {
            kind: *kind,
            unit: kind.unit(),
            value: 100,
            sample_count: 10,
            observation_digest: digest(10 + index as u8),
        })
        .collect::<Vec<_>>();
    let metrics = CellRoleMetricReceiptV1 {
        cell_id: split.parent_cell_id.clone(),
        generation: split.successor_generation,
        role: CellRoleV1::Communication,
        proposer_id: split.proposer_id.clone(),
        evaluator_id: split.evaluator_id.clone(),
        profile_digest: profile.content_digest().expect("profile"),
        baseline_digest: profile.no_change_baseline_digest,
        evaluation_window_digest: profile.future_window_digest,
        metrics,
        evidence_digest: digest(30),
        authority: AuthorityPosture::DENY_ALL,
    };
    let observations = metrics
        .metrics
        .iter()
        .map(|metric| RoleSplitMetricObservationBindingV1 {
            kind: metric.kind,
            observation_digest: metric.observation_digest,
        })
        .collect::<Vec<_>>();
    let bindings = RoleSplitMetricBindingSetV1 {
        role: CellRoleV1::Communication,
        profile_digest: profile.content_digest().expect("profile"),
        metric_receipt_digest: metrics.content_digest(&profile).expect("metrics"),
        observations,
        authority: AuthorityPosture::DENY_ALL,
    };
    (profile, metrics, bindings)
}

#[test]
fn generic_binding_covers_all_communication_metrics() {
    let split = split();
    let (profile, mut metrics, bindings) = communication_bindings(&split);
    bindings
        .validate_against(&profile, &metrics)
        .expect("validate");
    metrics.metrics[0].observation_digest = Digest32::of_bytes(b"tamper");
    assert!(bindings.validate_against(&profile, &metrics).is_err());
}

#[test]
fn admission_replays_only_complete_evaluation_with_matching_metric_scope() {
    let mut split = split();
    let (profile, metrics, bindings) = communication_bindings(&split);
    let receipt = RoleSplitMetricAdmissionV1::admit(&split, &profile, &metrics, bindings.clone())
        .expect("admission");
    receipt
        .verify(&split, &profile, &metrics, &bindings)
        .expect("replay");

    let mut other_scope = metrics.clone();
    other_scope.cell_id = StableId::new("other.cell").expect("cell");
    assert_eq!(
        receipt.verify(&split, &profile, &other_scope, &bindings),
        Err(RoleSplitMetricBindingErrorV1::ReceiptMismatch)
    );
    split.evaluation.evaluation_receipt_digest = Digest32::ZERO;
    assert!(matches!(
        receipt.verify(&split, &profile, &metrics, &bindings),
        Err(RoleSplitMetricBindingErrorV1::Split(_))
    ));
}
