use super::*;
use pretty_assertions::assert_eq;

#[test]
fn persisted_product_qualification_is_consumed_with_its_estimator_execution() {
    let mut fixture = fixture();
    let frozen = freeze_product_evaluation_plan_v1(
        fixture.cross_fold.clone(),
        fixture.roles.clone(),
        fixture.sources.clone(),
        &fixture.candidate_plan,
        &fixture.baseline_plan,
    )
    .expect("freeze product plan");
    let owner = FencedFinalHoldoutOwnerV1::initialize(
        MemoryCas::default(),
        digest("normal-consumption-holdout"),
        HoldoutWriterFenceV1 {
            owner_id: id("evaluation-owner"),
            generation: 1,
            lease_digest: digest("normal-consumption-lease"),
        },
    )
    .expect("fenced owner");
    let mut runner = ProductEvaluationRunnerV1::new(owner);
    let temporal = runner
        .evaluate_temporal_comparison(
            &frozen,
            &fixture.candidate_plan,
            &fixture.baseline_plan,
            &mut fixture.provider,
        )
        .expect("actual estimator comparison");
    let context_principal = |name| AuthenticatedPrincipalV1 {
        principal_id: id(name),
        credential_chain_digest: digest("template-credential"),
        signing_key_digest: digest("template-key"),
        scope_digest: digest("template-scope"),
        authority_epoch: 7,
        authenticated_at: 1,
        expires_at: 100,
    };
    let template = runner
        .qualification_bundle(
            &temporal,
            &ProductQualificationContextV1 {
                generator: context_principal("template-generator"),
                evaluator: context_principal("template-evaluator"),
                retention_receipt_digests: Vec::new(),
                unlearning_receipt_digest: Digest32::ZERO,
            },
        )
        .expect("unsigned template");
    let (context, _, _) = signed_context(&template, &fixture.roles);
    let bundle = runner
        .qualification_bundle(&temporal, &context)
        .expect("estimator-bound bundle");
    let (_, evidence, verifier) = signed_context(&bundle, &fixture.roles);
    let mut sink = Sink::default();
    let qualification = runner
        .qualify_and_persist(
            &temporal,
            &context,
            &evidence,
            ProductTimingEvidenceV1::Qualification,
            &verifier,
            /*now*/ 50,
            &mut sink,
        )
        .expect("product qualification publication");
    let consumed = consume_product_qualification_v1(
        &temporal,
        &qualification,
        &bundle,
        &fixture.roles,
        &evidence,
        &verifier,
        /*now*/ 51,
    )
    .expect("current product consumption");

    assert_eq!(fixture.provider.release_count, 1);
    assert_eq!(sink.persisted, vec![qualification.publication_digest]);
    assert_eq!(consumed.qualification(), &qualification);
    assert!(!consumed.consumption_digest().is_zero());
    assert!(!consumed.qualification().authority.grants_any());
}

#[path = "product_consumption_original_tests.rs"]
mod original_boundaries;
