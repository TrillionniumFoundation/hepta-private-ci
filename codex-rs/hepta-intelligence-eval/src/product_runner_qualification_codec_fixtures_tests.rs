//! Original runner fixtures and test-only signatures; no observed user history.

use super::*;
use pretty_assertions::assert_eq;

pub(super) struct QualifiedFixture {
    pub(super) capsule: StoredQualificationCapsuleV1,
    pub(super) bundle: IndependentEvaluationBundleV1,
    pub(super) roles: Vec<MetricRoleContractV2>,
    pub(super) verifier: LearningEvidenceVerifierV1,
}

pub(super) fn qualified_fixture(mut source: Fixture) -> QualifiedFixture {
    let scope = source.cross_fold.claim_scope;
    if scope == EvaluationClaimScopeV1::SystemLongitudinal {
        let inputs = source.provider.inputs.as_mut().expect("original inputs");
        inputs.snapshot_ids = vec![id("snapshot-3"), id("snapshot-1"), id("snapshot-2")];
        inputs.future_window_ids = vec![id("other-window"), id("final-window")];
    }
    let frozen = freeze_product_evaluation_plan_v1(
        source.cross_fold,
        source.roles.clone(),
        source.sources,
        &source.candidate_plan,
        &source.baseline_plan,
    )
    .expect("original product freezer");
    let owner = FencedFinalHoldoutOwnerV1::initialize(
        MemoryCas::default(),
        digest("qualification-codec-holdout"),
        HoldoutWriterFenceV1 {
            owner_id: id("qualification-codec-owner"),
            generation: 1,
            lease_digest: digest("qualification-codec-lease"),
        },
    )
    .expect("original fenced owner");
    let mut runner = ProductEvaluationRunnerV1::new(owner);
    let temporal = runner
        .evaluate_temporal_comparison_strict_support_v3(
            &frozen,
            &source.candidate_plan,
            &source.baseline_plan,
            &mut source.provider,
        )
        .expect("original estimator");
    assert_eq!(source.provider.release_count, 1);

    let placeholder = |name: &str| AuthenticatedPrincipalV1 {
        principal_id: id(name),
        credential_chain_digest: digest(&format!("{name}-credential")),
        signing_key_digest: digest(&format!("{name}-key")),
        scope_digest: digest("placeholder-scope"),
        authority_epoch: 7,
        authenticated_at: 1,
        expires_at: 100,
    };
    let template = runner
        .qualification_bundle(
            &temporal,
            &ProductQualificationContextV1 {
                generator: placeholder("template-generator"),
                evaluator: placeholder("template-evaluator"),
                retention_receipt_digests: Vec::new(),
                unlearning_receipt_digest: Digest32::ZERO,
            },
        )
        .expect("original qualification template");
    let (mut context, _, _) = signed_context(&template, &source.roles);
    context.retention_receipt_digests = vec![digest("retention-a"), digest("retention-b")];
    context.retention_receipt_digests.sort_unstable();
    context.retention_receipt_digests.reverse();
    context.unlearning_receipt_digest = digest("unlearning-receipt");
    let bundle = runner
        .qualification_bundle(&temporal, &context)
        .expect("original qualification bundle");
    let (evidence, timing, verifier) = match scope {
        EvaluationClaimScopeV1::Qualification => {
            let (_, evidence, verifier) = signed_context(&bundle, &source.roles);
            (
                evidence,
                StoredQualificationTimingV1::Qualification,
                verifier,
            )
        }
        EvaluationClaimScopeV1::SystemLongitudinal => longitudinal_evidence(&bundle, &source.roles),
    };
    let timing_ref = match &timing {
        StoredQualificationTimingV1::Qualification => ProductTimingEvidenceV1::Qualification,
        StoredQualificationTimingV1::SystemLongitudinal {
            timing,
            minimum_window_micros,
        } => ProductTimingEvidenceV1::SystemLongitudinal {
            timing,
            minimum_window_micros: *minimum_window_micros,
        },
    };
    let mut sink = Sink::default();
    let receipt = runner
        .qualify_and_persist(
            &temporal, &context, &evidence, timing_ref, &verifier, /*now*/ 50, &mut sink,
        )
        .expect("original signed qualification and test sink");
    assert_eq!(sink.persisted, vec![receipt.publication_digest]);
    QualifiedFixture {
        capsule: StoredQualificationCapsuleV1 {
            request: StoredQualificationRequestV1 {
                context,
                evidence,
                timing,
                qualified_at: 50,
            },
            receipt,
        },
        bundle,
        roles: source.roles,
        verifier,
    }
}

fn longitudinal_evidence(
    bundle: &IndependentEvaluationBundleV1,
    roles: &[MetricRoleContractV2],
) -> (
    SignedEvaluationEvidenceV1,
    StoredQualificationTimingV1,
    LearningEvidenceVerifierV1,
) {
    let keys = [
        SigningKey::from_bytes(&[41; 32]),
        SigningKey::from_bytes(&[42; 32]),
        SigningKey::from_bytes(&[43; 32]),
    ];
    let scope = bundle.generator.scope_digest;
    let principals = [
        bundle.generator.clone(),
        bundle.evaluator.clone(),
        AuthenticatedPrincipalV1 {
            principal_id: id("observer"),
            credential_chain_digest: digest("observer-credential"),
            signing_key_digest: Digest32::of_bytes(&keys[2].verifying_key().to_bytes()),
            scope_digest: scope,
            authority_epoch: 7,
            authenticated_at: 1,
            expires_at: 100,
        },
    ];
    let signer_roles = [
        LearningEvidenceRoleV1::Generator,
        LearningEvidenceRoleV1::Evaluator,
        LearningEvidenceRoleV1::Observer,
    ];
    let signers = principals
        .iter()
        .zip(keys.iter())
        .zip(signer_roles.iter())
        .map(|((principal, key), role)| TrustedLearningSignerV1 {
            principal: principal.clone(),
            controller_id: principal.principal_id.clone(),
            verifying_key: key.verifying_key().to_bytes(),
            roles: vec![*role],
            revoked_at: None,
        })
        .collect();
    let verifier = LearningEvidenceVerifierV1::new(LearningEvidenceTrustV1 {
        scope_digest: scope,
        objective_digest: bundle.objective_digest,
        authority_epoch: 7,
        signers,
    })
    .expect("three independent test signers");
    let sign = |index: usize, payload: &[u8], issued_at: u64| {
        let mut evidence = SignedLearningEvidenceV1 {
            evidence_id: id(&format!("capsule-evidence-{index}")),
            principal_id: principals[index].principal_id.clone(),
            role: signer_roles[index],
            trust_digest: verifier.trust_digest(),
            scope_digest: scope,
            objective_digest: bundle.objective_digest,
            authority_epoch: 7,
            issued_at,
            expires_at: 90,
            payload_digest: Digest32::of_bytes(payload),
            signature: [0; 64],
        };
        evidence.signature = keys[index].sign(&evidence.signing_bytes()).to_bytes();
        evidence
    };
    let mut timing = LongitudinalTimeEvidenceV1 {
        frozen_unix_micros: 10,
        windows: vec![
            crate::ObservedFutureWindowV1 {
                window_id: id("other-window"),
                snapshot_id: id("snapshot-3"),
                starts_unix_micros: 11,
                ends_unix_micros: 25,
                observation_count: 128,
                observed_source_cut: digest("first-test-cut"),
            },
            crate::ObservedFutureWindowV1 {
                window_id: id("final-window"),
                snapshot_id: id("snapshot-1"),
                starts_unix_micros: 26,
                ends_unix_micros: 40,
                observation_count: 256,
                observed_source_cut: digest("second-test-cut"),
            },
        ],
        observer: sign(/*index*/ 2, b"placeholder", /*issued_at*/ 45),
    };
    let observed =
        crate::future_window_signing_payload_v1(bundle, &timing, /*minimum_window_micros*/ 10)
            .expect("virtual-window signing payload");
    timing.observer = sign(/*index*/ 2, &observed, /*issued_at*/ 45);
    let evaluated = crate::longitudinal_evaluation_signing_payload_v3(
        bundle, roles, &timing, /*minimum_window_micros*/ 10,
    )
    .expect("longitudinal signing payload");
    let evidence = SignedEvaluationEvidenceV1 {
        generator_plan: sign(
            /*index*/ 0,
            bundle.frozen_plan.plan_digest.as_array(),
            /*issued_at*/ 10,
        ),
        evaluator_bundle: sign(/*index*/ 1, &evaluated, /*issued_at*/ 50),
    };
    (
        evidence,
        StoredQualificationTimingV1::SystemLongitudinal {
            timing,
            minimum_window_micros: 10,
        },
        verifier,
    )
}

pub(super) fn assert_capsule_eq(
    actual: &StoredQualificationCapsuleV1,
    expected: &StoredQualificationCapsuleV1,
) {
    assert_eq!(actual.receipt, expected.receipt);
    let actual = &actual.request;
    let expected = &expected.request;
    assert_eq!(actual.context.generator, expected.context.generator);
    assert_eq!(actual.context.evaluator, expected.context.evaluator);
    assert_eq!(
        actual.context.retention_receipt_digests,
        expected.context.retention_receipt_digests
    );
    assert_eq!(
        actual.context.unlearning_receipt_digest,
        expected.context.unlearning_receipt_digest
    );
    assert_eq!(actual.evidence, expected.evidence);
    assert_eq!(actual.qualified_at, expected.qualified_at);
    match (&actual.timing, &expected.timing) {
        (
            StoredQualificationTimingV1::Qualification,
            StoredQualificationTimingV1::Qualification,
        ) => {}
        (
            StoredQualificationTimingV1::SystemLongitudinal {
                timing: actual,
                minimum_window_micros: actual_minimum,
            },
            StoredQualificationTimingV1::SystemLongitudinal {
                timing: expected,
                minimum_window_micros: expected_minimum,
            },
        ) => {
            assert_eq!(actual, expected);
            assert_eq!(actual_minimum, expected_minimum);
        }
        _ => panic!("stored timing mode changed"),
    }
}
