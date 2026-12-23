use super::*;
use crate::CellRoleMetricV1;

use crate::cell_split_tests::split;

fn digest(seed: u8) -> Digest32 {
    Digest32::from_array([seed; 32])
}

fn profile() -> CellRoleMetricProfileV1 {
    CellRoleMetricProfileV1::standard_for_role(
        CellRoleV1::Plasticity,
        digest(/*seed*/ 150),
        digest(/*seed*/ 151),
        digest(/*seed*/ 152),
        digest(/*seed*/ 153),
    )
}

fn metrics(split: &CellSplitV1, profile: &CellRoleMetricProfileV1) -> CellRoleMetricReceiptV1 {
    CellRoleMetricReceiptV1 {
        cell_id: split.parent_cell_id.clone(),
        generation: split.successor_generation,
        role: CellRoleV1::Plasticity,
        proposer_id: split.proposer_id.clone(),
        evaluator_id: split.evaluator_id.clone(),
        profile_digest: profile.content_digest().expect("profile"),
        baseline_digest: profile.no_change_baseline_digest,
        evaluation_window_digest: profile.future_window_digest,
        metrics: profile
            .required_metrics
            .iter()
            .map(|kind| CellRoleMetricV1 {
                kind: *kind,
                unit: kind.unit(),
                value: 1,
                sample_count: 1,
                observation_digest: digest(kind.tag()),
            })
            .collect(),
        evidence_digest: digest(/*seed*/ 154),
        authority: AuthorityPosture::DENY_ALL,
    }
}

fn evidence(
    split: &CellSplitV1,
    profile: &CellRoleMetricProfileV1,
    metrics: &CellRoleMetricReceiptV1,
) -> RoleSplitAdmissionEvidenceV1 {
    let observation = |kind| {
        metrics
            .metrics
            .iter()
            .find(|metric| metric.kind == kind)
            .expect("metric")
            .observation_digest
    };
    RoleSplitAdmissionEvidenceV1 {
        role: CellRoleV1::Plasticity,
        candidate_artifact_digest: digest(/*seed*/ 160),
        candidate_artifact_receipt_digest: digest(/*seed*/ 161),
        candidate_qualification_digest: digest(/*seed*/ 162),
        trust_region_digest: digest(/*seed*/ 163),
        rollback_predecessor_digest: split.rollback_predecessor_digest,
        no_change_baseline_digest: profile.no_change_baseline_digest,
        retention_receipt_digest: observation(CellRoleMetricKindV1::PlasticityRetention),
        forgetting_receipt_digest: observation(CellRoleMetricKindV1::PlasticityForgetting),
        rollback_receipt_digest: observation(CellRoleMetricKindV1::PlasticityRollback),
        resource_receipt_digest: observation(CellRoleMetricKindV1::PlasticityResourceCost),
        future_window_digest: profile.future_window_digest,
        metric_profile_digest: profile.content_digest().expect("profile"),
        metric_receipt_digest: metrics.content_digest(profile).expect("metrics"),
        proposer_id: split.proposer_id.clone(),
        evaluator_id: split.evaluator_id.clone(),
        authority: AuthorityPosture::DENY_ALL,
    }
}

#[test]
fn admission_binds_candidate_artifact_and_role_metrics_without_activation() {
    let split = split();
    let profile = profile();
    let metrics = metrics(&split, &profile);
    let evidence = evidence(&split, &profile, &metrics);
    let receipt =
        RoleSplitAdmissionV1::admit(&split, evidence, &profile, &metrics).expect("admission");
    RoleSplitAdmissionV1::verify(&split, &receipt, &profile, &metrics).expect("replay");
    assert_eq!(receipt.evidence.authority, AuthorityPosture::DENY_ALL);
    assert_ne!(
        receipt.evidence.candidate_artifact_digest,
        split.parent_bundle_digest
    );
}

#[test]
fn admission_rejects_candidate_parent_reuse() {
    let split = split();
    let profile = profile();
    let metrics = metrics(&split, &profile);
    let mut evidence = evidence(&split, &profile, &metrics);
    evidence.candidate_artifact_digest = split.parent_bundle_digest;
    assert_eq!(
        RoleSplitAdmissionV1::admit(&split, evidence, &profile, &metrics),
        Err(RoleSplitAdmissionErrorV1::CandidateEqualsParent)
    );
}

#[test]
fn admission_rejects_future_window_mismatch() {
    let split = split();
    let profile = profile();
    let metrics = metrics(&split, &profile);
    let mut evidence = evidence(&split, &profile, &metrics);
    evidence.future_window_digest = digest(/*seed*/ 200);
    assert_eq!(
        RoleSplitAdmissionV1::admit(&split, evidence, &profile, &metrics),
        Err(RoleSplitAdmissionErrorV1::FutureWindowMismatch)
    );
}

#[test]
fn replay_rejects_incomplete_final_evaluation() {
    let mut split = split();
    let profile = profile();
    let metrics = metrics(&split, &profile);
    let evidence = evidence(&split, &profile, &metrics);
    let receipt =
        RoleSplitAdmissionV1::admit(&split, evidence, &profile, &metrics).expect("admission");
    split.evaluation.evaluation_receipt_digest = Digest32::ZERO;
    assert!(matches!(
        RoleSplitAdmissionV1::verify(&split, &receipt, &profile, &metrics),
        Err(RoleSplitAdmissionErrorV1::Split(_))
    ));
}
