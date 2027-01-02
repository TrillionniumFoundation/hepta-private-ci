use super::*;
use crate::cell_split_tests::split;

fn id(value: &str) -> StableId {
    StableId::new(value).expect("id")
}

fn digest(seed: u8) -> Digest32 {
    Digest32::from_array([seed; 32])
}

fn signal() -> CellSplitProposalSignalV1 {
    CellSplitProposalSignalV1 {
        signal_id: id("signal.1"),
        role: CellRoleV1::Decision,
        parent_cell_id: id("cell.parent"),
        proposer_id: id("proposer"),
        evaluator_id: id("evaluator"),
        template_subject_digest: digest(/*seed*/ 1),
        no_change_baseline_digest: digest(/*seed*/ 2),
        future_window_digest: digest(/*seed*/ 3),
        telemetry_digest: digest(/*seed*/ 4),
        long_term_gain_digest: digest(/*seed*/ 5),
        negative_transfer_digest: digest(/*seed*/ 6),
        resource_pressure_digest: digest(/*seed*/ 7),
        benefit_ppm: 800_000,
        negative_transfer_ppm: 10_000,
        resource_cost_ppm: 20_000,
        evaluation_receipt_digest: digest(/*seed*/ 8),
        retention_receipt_digest: digest(/*seed*/ 9),
        negative_transfer_receipt_digest: digest(/*seed*/ 10),
        cost_receipt_digest: digest(/*seed*/ 11),
        authority: AuthorityPosture::DENY_ALL,
    }
}

#[test]
fn signal_digest_changes_when_validated_telemetry_changes() {
    let value = signal();
    value.validate().expect("valid signal");
    let mut changed = value.clone();
    changed.telemetry_digest = digest(/*seed*/ 12);
    changed.validate().expect("second valid signal");
    assert_ne!(value.content_digest(), changed.content_digest());
}

fn governance() -> CellSplitProposalGovernanceV1 {
    CellSplitProposalGovernanceV1 {
        role: CellRoleV1::Decision,
        proposer_id: id("proposer"),
        evaluator_id: id("evaluator"),
        future_window_digest: digest(/*seed*/ 3),
        minimum_benefit_ppm: 500_000,
        maximum_negative_transfer_ppm: 50_000,
        maximum_resource_cost_ppm: 50_000,
    }
}

#[test]
fn governance_keeps_proposer_and_evaluator_separate() {
    let mut governance = governance();
    governance.validate().expect("valid governance");
    governance.evaluator_id = governance.proposer_id.clone();
    assert_eq!(
        governance.validate(),
        Err(CellSplitProposalPlannerErrorV1::IndependentEvaluator)
    );
}

#[test]
fn evaluation_references_do_not_replace_the_bound_template_subject() {
    let mut template = split();
    let template_subject = template
        .evaluation_subject_digest()
        .expect("template subject");
    let template_evidence = template.evidence_digest;
    template.evaluation.evaluation_receipt_digest = Digest32::ZERO;
    let mut signal = signal();
    signal.template_subject_digest = template_subject;
    let output = CellSplitProposalPlannerV1::plan(&signal, &governance(), template.clone())
        .expect("complete split");
    assert_eq!(
        output.evaluation_subject_digest().expect("subject"),
        template_subject
    );
    assert_eq!(output.evidence_digest, template_evidence);
    assert_eq!(
        output.evaluation.evaluation_receipt_digest,
        signal.evaluation_receipt_digest
    );
    assert_eq!(
        output.evaluation.retention_receipt_digest,
        signal.retention_receipt_digest
    );
    assert_ne!(output.evidence_digest, signal.content_digest());

    template.parent_bundle_digest = digest(/*seed*/ 16);
    assert_eq!(
        CellSplitProposalPlannerV1::plan(&signal, &governance(), template),
        Err(CellSplitProposalPlannerErrorV1::TemplateMismatch)
    );
}

#[cfg(test)]
mod cell_roles_source_tests {
    use super::*;

    fn id(value: &str) -> StableId {
        StableId::new(value).expect("id")
    }

    fn digest(seed: u8) -> Digest32 {
        Digest32::from_array([seed; 32])
    }

    fn signal() -> CellSplitProposalSignalV1 {
        CellSplitProposalSignalV1 {
            signal_id: id("signal.1"),
            role: CellRoleV1::Decision,
            parent_cell_id: id("cell.parent"),
            proposer_id: id("proposer"),
            evaluator_id: id("evaluator"),
            template_subject_digest: digest(/*seed*/ 1),
            no_change_baseline_digest: digest(/*seed*/ 2),
            future_window_digest: digest(/*seed*/ 3),
            telemetry_digest: digest(/*seed*/ 4),
            long_term_gain_digest: digest(/*seed*/ 5),
            negative_transfer_digest: digest(/*seed*/ 6),
            resource_pressure_digest: digest(/*seed*/ 7),
            benefit_ppm: 800_000,
            negative_transfer_ppm: 10_000,
            resource_cost_ppm: 20_000,
            evaluation_receipt_digest: digest(/*seed*/ 8),
            retention_receipt_digest: digest(/*seed*/ 9),
            negative_transfer_receipt_digest: digest(/*seed*/ 10),
            cost_receipt_digest: digest(/*seed*/ 11),
            authority: AuthorityPosture::DENY_ALL,
        }
    }

    #[test]
    fn signal_is_validated_and_content_digest_is_stable() {
        let value = signal();
        value.validate().expect("valid signal");
        assert_eq!(value.content_digest(), value.content_digest());
    }

    #[test]
    fn governance_keeps_proposer_and_evaluator_separate() {
        let mut governance = CellSplitProposalGovernanceV1 {
            role: CellRoleV1::Decision,
            proposer_id: id("proposer"),
            evaluator_id: id("evaluator"),
            future_window_digest: digest(/*seed*/ 3),
            minimum_benefit_ppm: 500_000,
            maximum_negative_transfer_ppm: 50_000,
            maximum_resource_cost_ppm: 50_000,
        };
        governance.validate().expect("valid governance");
        governance.evaluator_id = governance.proposer_id.clone();
        assert_eq!(
            governance.validate(),
            Err(CellSplitProposalPlannerErrorV1::IndependentEvaluator)
        );
    }
}
