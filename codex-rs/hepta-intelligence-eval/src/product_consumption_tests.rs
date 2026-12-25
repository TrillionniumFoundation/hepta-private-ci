use super::*;
use pretty_assertions::assert_eq;

struct ConsumptionFixture {
    temporal: ProductTemporalEvaluationReceiptV1,
    qualification: ProductQualificationReceiptV1,
    bundle: IndependentEvaluationBundleV1,
    roles: Vec<MetricRoleContractV2>,
    evidence: SignedEvaluationEvidenceV1,
    verifier: LearningEvidenceVerifierV1,
}

fn consumption_fixture() -> ConsumptionFixture {
    let mut fixture = fixture();
    let frozen = freeze_product_evaluation_plan_v1(
        fixture.cross_fold.clone(),
        fixture.roles.clone(),
        fixture.sources.clone(),
        &fixture.candidate_plan,
        &fixture.baseline_plan,
    )
    .expect("freeze product plan");
    let owner = FencedFinalHoldoutOwnerV1::initialize_source16d_v1(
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
    assert_eq!(
        (fixture.provider.release_count, sink.persisted),
        (1, vec![qualification.publication_digest])
    );
    ConsumptionFixture {
        temporal,
        qualification,
        bundle,
        roles: fixture.roles,
        evidence,
        verifier,
    }
}

#[test]
fn persisted_product_qualification_is_consumed_with_its_estimator_execution() {
    let value = consumption_fixture();
    let consumed = consume_product_qualification_v1(
        &value.temporal,
        &value.qualification,
        &value.bundle,
        &value.roles,
        &value.evidence,
        &value.verifier,
        /*now*/ 51,
    )
    .expect("current product consumption");

    assert_eq!(consumed.qualification(), &value.qualification);
    assert!(!consumed.consumption_digest().is_zero());
    assert!(!consumed.qualification().authority.grants_any());
}

#[test]
fn product_consumption_rejects_foreign_bundle_and_metric_roles() {
    let value = consumption_fixture();
    let mut foreign_bundle = value.bundle.clone();
    foreign_bundle.dataset_digest = digest("foreign-dataset");
    assert!(matches!(
        consume_product_qualification_v1(
            &value.temporal,
            &value.qualification,
            &foreign_bundle,
            &value.roles,
            &value.evidence,
            &value.verifier,
            /*now*/ 51,
        ),
        Err(ProductEvaluationError::Binding(
            "product qualification consumption"
        ))
    ));
    assert!(matches!(
        consume_product_qualification_v1(
            &value.temporal,
            &value.qualification,
            &value.bundle,
            &[],
            &value.evidence,
            &value.verifier,
            /*now*/ 51,
        ),
        Err(ProductEvaluationError::Binding(
            "product qualification consumption"
        ))
    ));
}

#[test]
fn product_consumption_rejects_modified_execution_and_qualification_receipts() {
    let value = consumption_fixture();
    let mut temporal = value.temporal.clone();
    temporal.execution_digest = digest("foreign-execution");
    assert!(matches!(
        consume_product_qualification_v1(
            &temporal,
            &value.qualification,
            &value.bundle,
            &value.roles,
            &value.evidence,
            &value.verifier,
            /*now*/ 51,
        ),
        Err(ProductEvaluationError::Integrity(_))
    ));
    let mut qualification = value.qualification.clone();
    qualification.temporal_execution_digest = digest("foreign-qualification-execution");
    assert!(matches!(
        consume_product_qualification_v1(
            &value.temporal,
            &qualification,
            &value.bundle,
            &value.roles,
            &value.evidence,
            &value.verifier,
            /*now*/ 51,
        ),
        Err(ProductEvaluationError::Integrity(_))
    ));
}

#[test]
fn product_consumption_rechecks_signatures_and_expiration_at_use_time() {
    let value = consumption_fixture();
    let mut evidence = value.evidence.clone();
    evidence.evaluator_bundle.signature[0] ^= 1;
    assert!(matches!(
        consume_product_qualification_v1(
            &value.temporal,
            &value.qualification,
            &value.bundle,
            &value.roles,
            &evidence,
            &value.verifier,
            /*now*/ 51,
        ),
        Err(ProductEvaluationError::Signed(_))
    ));
    assert!(matches!(
        consume_product_qualification_v1(
            &value.temporal,
            &value.qualification,
            &value.bundle,
            &value.roles,
            &value.evidence,
            &value.verifier,
            /*now*/ 91,
        ),
        Err(ProductEvaluationError::Signed(_))
    ));
}
