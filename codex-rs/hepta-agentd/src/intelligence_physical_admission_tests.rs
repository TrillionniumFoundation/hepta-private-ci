//! Binding regressions at the current opaque physical admission boundary.
//! These receipt fixtures test binding only; they do not authenticate a signer,
//! install a product owner, or invoke a physical effect.

use super::*;
use crate::intuition_policy_service::finish_canonical_admission;
use codex_hepta_intelligence::AuthenticatedIntuitionDecisionV3;
use codex_hepta_intuition::CalibratedCandidatePropensityV1;
use codex_hepta_intuition::CanonicalRiskRuleV1;
use codex_hepta_intuition::ProductionDispositionV1;
use codex_hepta_intuition::ProductionIntuitionReceiptV1;
use codex_hepta_intuition::RiskClass;
use codex_hepta_learning_ledger::AppendDisposition;
use codex_hepta_learning_ledger::AppendReceipt;
use pretty_assertions::assert_eq;

fn selected_receipt(
    candidate: StableId,
    probability: ProbabilityQ32,
) -> crate::AgentdIntuitionDecisionReceiptV2 {
    crate::AgentdIntuitionDecisionReceiptV2 {
        decision: AuthenticatedIntuitionDecisionV3 {
            decision: ProductionIntuitionReceiptV1 {
                decision_id: id("decision:physical-admission-binding"),
                original_risk_class: RiskClass::Low,
                matched_risk_rule: CanonicalRiskRuleV1::HighOnlySlowPath,
                disposition: ProductionDispositionV1::Selected(candidate.clone()),
                propensities: vec![CalibratedCandidatePropensityV1 {
                    candidate_id: candidate,
                    probability,
                }],
                abstain_probability: ProbabilityQ32::ZERO,
                slow_path_probability: ProbabilityQ32::ZERO,
                profile_digest: digest("binding-profile"),
                legacy_receipt_digest: digest("binding-legacy-receipt"),
                receipt_digest: digest("binding-policy-receipt"),
                authority: AuthorityPosture::DENY_ALL,
            },
            profile_digest: digest("binding-profile"),
            scoring_commitment_digest: digest("binding-scoring"),
            assignment_commitment_digest: digest("binding-assignment"),
            trust_digest: digest("binding-trust"),
            completeness_payload_digest: digest("binding-completeness"),
            profile_qualification_payload_digest: digest("binding-qualification"),
            runtime_payload_digest: digest("binding-runtime"),
            authentication_digest: digest("binding-authentication"),
        },
        host_binding_digest: digest("binding-host"),
        production_record_id: Some(id("record:physical-admission-binding")),
        learning: Some(AppendReceipt {
            disposition: AppendDisposition::Appended,
            sequence: codex_hepta_types::LogicalSequence::new(1).expect("valid test sequence"),
            event_digest: digest("binding-event"),
            chain_digest: digest("binding-chain"),
        }),
        service_receipt_digest: digest("binding-service"),
    }
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn decision_disposition_without_append_never_authorizes_physical_progression() {
    let (value, trust) = signed_fixture();
    let directory = authority_test_directory().expect("private authority directory");
    let path = directory.path().join("authority.json");
    write_authority_file(
        &path,
        &value.owners,
        value.request.snapshot.revocation_frontier_digest(),
    );
    let runner = fixture_runner(path, authority_verifier())
        .expect("runner")
        .with_evaluation_trust(trust)
        .expect("host-root evaluation trust");
    let admitted = runner
        .prepare_and_admit(&mut product_test_coordinator(), value.request, value.inputs)
        .await
        .expect("real prepared and attached binding");
    let AgentdIntelligenceAdmittedOutcomeV1::Ready { prepared, .. } = &admitted else {
        panic!("signed preparation must select its allowed candidate");
    };
    let codex_hepta_intelligence::AdvisoryDecisionV1::Selected {
        candidate_id,
        propensity,
    } = &prepared.envelope.decision.decision
    else {
        panic!("expected a selected decision");
    };
    let receipt = selected_receipt(candidate_id.clone(), *propensity);
    let complete = finish_canonical_admission(Ok(admitted.clone()), Some(receipt.clone()))
        .expect("positive control binds the same selected decision and attachment");
    assert_eq!(complete.policy_receipt(), Some(&receipt));
    assert!(complete.binding_digest().is_some());

    let mut missing_append = receipt.clone();
    missing_append.learning = None;
    assert!(finish_canonical_admission(Ok(admitted.clone()), Some(missing_append)).is_err());

    let mut missing_record = receipt;
    missing_record.production_record_id = None;
    assert!(finish_canonical_admission(Ok(admitted.clone()), Some(missing_record)).is_err());

    // The legacy mutable Acknowledged/Indeterminate DTO cannot construct this
    // opaque admission. Compatibility is explicit and still cannot dispatch.
    let compatibility = finish_canonical_admission(Ok(admitted), /*policy_receipt*/ None)
        .expect("compatibility retains the original prepared result");
    assert!(compatibility.require_physical_admission().is_err());
}
