//! Compatibility between the original execution journal and current cohort rules.
use super::*;
use pretty_assertions::assert_eq;

fn qualified_original() -> ProductQualificationReceiptV1 {
    let mut original = Harness::new();
    let executed = original
        .run()
        .expect("original independently signed execution");
    let bundle = original
        .runner
        .qualification_bundle(&executed, &original.context)
        .expect("original qualification bundle");
    let (context, signed, verifier) = signed_context(&bundle, &original.fixture.roles);
    let mut sink = Sink::default();
    original
        .runner
        .qualify_and_persist(
            &executed,
            &context,
            &signed,
            ProductTimingEvidenceV1::Qualification,
            &verifier,
            50,
            &mut sink,
        )
        .expect("original signed publication")
}

#[test]
fn existing_v3_qualification_retains_exact_evidence_and_full_decision_seal() {
    let mut legacy = qualified_original();
    legacy.evidence_digest = original_v3_writer_evidence(&legacy);
    legacy.receipt_seal = original_v3_writer_seal(&legacy);
    let retained = (legacy.evidence_digest, legacy.receipt_seal);
    legacy
        .validate_integrity()
        .expect("existing original v3 publication");
    assert_eq!((legacy.evidence_digest, legacy.receipt_seal), retained);
    assert_eq!(
        product_qualification_evidence_digest(&legacy),
        original_v3_writer_evidence(&legacy),
    );
    let changes: [fn(&mut ProductQualificationReceiptV1); 4] = [
        |receipt| receipt.decision.decision.evaluation_id = id("changed-original-evaluation"),
        |receipt| receipt.decision.decision.baseline_id = id("changed-original-baseline"),
        |receipt| {
            receipt
                .decision
                .decision
                .failed_metrics
                .push(id("changed-original-metric"))
        },
        |receipt| {
            receipt.decision.decision.disposition = match receipt.decision.decision.disposition {
                IndependentEvaluationDispositionV1::EligibleForIndependentSelection => {
                    IndependentEvaluationDispositionV1::Ineligible
                }
                _ => IndependentEvaluationDispositionV1::EligibleForIndependentSelection,
            }
        },
    ];
    for change in changes {
        let mut changed = legacy.clone();
        change(&mut changed);
        assert!(changed.validate_integrity().is_err());
        assert_eq!((changed.evidence_digest, changed.receipt_seal), retained);
    }
}

#[test]
fn new_v4_qualification_does_not_accept_a_v3_evidence_downgrade() {
    let original = qualified_original();
    assert!(
        product_qualification_commitment_bytes(&original)
            .starts_with(b"hepta.intelligence-eval.product-qualification.v4")
    );
    original
        .validate_integrity()
        .expect("new full-decision v4 publication");
    let mut changed = original.clone();
    changed.evidence_digest = original_v3_writer_evidence(&changed);
    assert_ne!(changed.evidence_digest, original.evidence_digest);
    assert!(changed.validate_integrity().is_err());
}

#[test]
fn original_shared_plan_encoding_retains_its_final_cohort_commitment() {
    let original = Harness::new();
    let frozen = &original.frozen;
    assert_eq!(
        product_plan_seal(frozen).expect("composed plan seal"),
        original_shared_plan_seal(frozen).expect("exact original shared writer")
    );
    let mut changed = frozen.clone();
    changed.final_cohort_digest = digest("changed-declared-cohort");
    assert!(changed.validate_integrity().is_err());
}

// Exact existing writer bodies, retained independently of the composed reader.
fn original_v3_writer_evidence(receipt: &ProductQualificationReceiptV1) -> Digest32 {
    let mut bytes = b"hepta.intelligence-eval.product-qualification.v3".to_vec();
    for digest in [
        receipt.temporal_execution_digest,
        receipt.objective_digest,
        receipt.dataset_digest,
        receipt.decision.decision.evidence_digest,
        receipt.decision.trust_digest,
        receipt.decision.authentication_digest,
        receipt.publication_digest,
    ] {
        bytes.extend_from_slice(digest.as_array());
    }
    push_id(&mut bytes, &receipt.candidate_id);
    push_principal(&mut bytes, &receipt.evaluator);
    push_principal(&mut bytes, &receipt.generator);
    bytes.push(match receipt.claim_scope {
        EvaluationClaimScopeV1::Qualification => 0,
        EvaluationClaimScopeV1::SystemLongitudinal => 1,
    });
    push_ids(&mut bytes, &receipt.snapshot_ids);
    bytes.push(u8::from(receipt.authority.grants_any()));
    bytes.push(u8::from(receipt.decision.decision.authority.grants_any()));
    Digest32::of_bytes(&bytes)
}

fn original_v3_writer_seal(receipt: &ProductQualificationReceiptV1) -> Digest32 {
    let mut bytes = b"hepta.intelligence-eval.product-qualification-receipt.v2".to_vec();
    bytes.extend_from_slice(original_v3_writer_evidence(receipt).as_array());
    bytes.extend_from_slice(receipt.evidence_digest.as_array());
    // Keep the evidence digest stable for existing signed publications.
    let decision = &receipt.decision.decision;
    push_id(&mut bytes, &decision.evaluation_id);
    push_id(&mut bytes, &decision.candidate_id);
    push_id(&mut bytes, &decision.baseline_id);
    bytes.push(decision.disposition.tag());
    push_ids(&mut bytes, &decision.failed_metrics);
    Digest32::of_bytes(&bytes)
}

fn original_shared_plan_seal(
    plan: &ProductFrozenEvaluationPlanV1,
) -> Result<Digest32, ProductEvaluationError> {
    let mut bytes = b"hepta.intelligence-eval.product-frozen-plan.v1".to_vec();
    for digest in [
        plan.frozen_plan.plan_digest,
        plan.frozen_plan.metric_contract_digest,
        plan.base_estimand_digest,
        plan.candidate_temporal_plan_digest,
        plan.baseline_temporal_plan_digest,
        plan.final_cohort_digest,
    ] {
        bytes.extend_from_slice(digest.as_array());
    }
    for contract in &plan.metric_contracts {
        push_id(&mut bytes, &contract.metric_id);
        bytes.push(match contract.direction {
            EvaluationDirectionV1::Maximize => 0,
            EvaluationDirectionV1::Minimize => 1,
        });
        match contract.safety_floor {
            Some(value) => {
                bytes.push(1);
                bytes.extend_from_slice(&value.raw().to_be_bytes());
            }
            None => bytes.push(0),
        }
    }
    for role in &plan.metric_roles {
        push_id(&mut bytes, &role.metric_id);
        match role.role {
            MetricRoleV2::PrimarySuperiority {
                minimum_improvement,
            } => {
                bytes.push(0);
                bytes.extend_from_slice(&minimum_improvement.raw().to_be_bytes());
            }
            MetricRoleV2::NonInferiority { maximum_regression } => {
                bytes.push(1);
                bytes.extend_from_slice(&maximum_regression.raw().to_be_bytes());
            }
            MetricRoleV2::AbsoluteConstraint => bytes.push(2),
        }
    }
    for source in &plan.metric_sources {
        push_id(&mut bytes, &source.metric_id);
        bytes.push(source.source.tag());
    }
    Ok(Digest32::of_bytes(&bytes))
}
