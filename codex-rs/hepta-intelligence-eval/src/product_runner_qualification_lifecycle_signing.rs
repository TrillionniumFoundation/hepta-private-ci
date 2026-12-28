//! Authored test signers and windows, bound to the actual E3 temporal receipt.

use super::*;

pub(super) struct RequestCase {
    pub(super) context: ProductQualificationContextV1,
    pub(super) evidence: SignedEvaluationEvidenceV1,
    pub(super) verifier: LearningEvidenceVerifierV1,
    pub(super) timing: StoredQualificationTimingV1,
}

impl RequestCase {
    pub(super) fn new<S: FinalHoldoutCasStoreV1>(
        case: &Case,
        runner: &ProductEvaluationRunnerV1<S>,
        temporal: &ProductTemporalEvaluationReceiptV1,
    ) -> TestResult<Self> {
        let principal = |name: &str| AuthenticatedPrincipalV1 {
            principal_id: id(name),
            credential_chain_digest: digest(&format!("{name}-credential")),
            signing_key_digest: digest(&format!("{name}-key")),
            scope_digest: digest("template-scope"),
            authority_epoch: 7,
            authenticated_at: 1,
            expires_at: 100,
        };
        let template = runner.qualification_bundle(
            temporal,
            &ProductQualificationContextV1 {
                generator: principal("template-generator"),
                evaluator: principal("template-evaluator"),
                retention_receipt_digests: Vec::new(),
                unlearning_receipt_digest: Digest32::ZERO,
            },
        )?;
        let (mut context, _, _) = signed_context(&template, &case.fixture.roles);
        context.retention_receipt_digests = vec![digest("retention-b"), digest("retention-a")];
        context.unlearning_receipt_digest = digest("test-unlearning-receipt");
        let bundle = runner.qualification_bundle(temporal, &context)?;
        let (evidence, timing, verifier) = match temporal.product_plan.frozen_plan.claim_scope {
            EvaluationClaimScopeV1::Qualification => {
                let (_, evidence, verifier) = signed_context(&bundle, &case.fixture.roles);
                (
                    evidence,
                    StoredQualificationTimingV1::Qualification,
                    verifier,
                )
            }
            EvaluationClaimScopeV1::SystemLongitudinal => {
                longitudinal_evidence(&bundle, &case.fixture.roles)?
            }
        };
        Ok(Self {
            context,
            evidence,
            verifier,
            timing,
        })
    }

    pub(super) fn timing(&self) -> ProductTimingEvidenceV1<'_> {
        match &self.timing {
            StoredQualificationTimingV1::Qualification => ProductTimingEvidenceV1::Qualification,
            StoredQualificationTimingV1::SystemLongitudinal {
                timing,
                minimum_window_micros,
            } => ProductTimingEvidenceV1::SystemLongitudinal {
                timing,
                minimum_window_micros: *minimum_window_micros,
            },
        }
    }

    pub(super) fn request(&self, now: u64) -> ProductQualificationPublicationRequestV1<'_> {
        ProductQualificationPublicationRequestV1 {
            context: &self.context,
            evidence: &self.evidence,
            timing: self.timing(),
            verifier: &self.verifier,
            now,
        }
    }

    pub(super) fn owned_request(&self, qualified_at: u64) -> StoredQualificationRequestV1 {
        StoredQualificationRequestV1 {
            context: self.context.clone(),
            evidence: self.evidence.clone(),
            timing: self.timing.clone(),
            qualified_at,
        }
    }

    pub(super) fn changed_trust(&self) -> TestResult<LearningEvidenceVerifierV1> {
        let signers = [
            (
                &self.context.generator,
                41,
                LearningEvidenceRoleV1::Generator,
                "generator-controller",
            ),
            (
                &self.context.evaluator,
                42,
                LearningEvidenceRoleV1::Evaluator,
                "evaluator-controller",
            ),
        ]
        .into_iter()
        .map(
            |(principal, byte, role, controller)| TrustedLearningSignerV1 {
                principal: principal.clone(),
                controller_id: id(controller),
                verifying_key: SigningKey::from_bytes(&[byte; 32])
                    .verifying_key()
                    .to_bytes(),
                roles: vec![role],
                revoked_at: Some(49),
            },
        )
        .collect();
        Ok(LearningEvidenceVerifierV1::new(LearningEvidenceTrustV1 {
            scope_digest: self.verifier.scope_digest(),
            objective_digest: self.verifier.objective_digest(),
            authority_epoch: self.verifier.authority_epoch(),
            signers,
        })?)
    }
}

pub(super) fn longitudinal_case() -> TestResult<Case> {
    let mut case = Case::new()?;
    case.fixture.cross_fold.claim_scope = EvaluationClaimScopeV1::SystemLongitudinal;
    let inputs = case
        .fixture
        .provider
        .inputs
        .as_mut()
        .expect("original fixture inputs");
    inputs.snapshot_ids = vec![id("snapshot-3"), id("snapshot-1"), id("snapshot-2")];
    inputs.future_window_ids = vec![id("other-window"), id("final-window")];
    case.frozen = freeze_product_evaluation_plan_v1(
        case.fixture.cross_fold.clone(),
        case.fixture.roles.clone(),
        case.fixture.sources.clone(),
        &case.fixture.candidate_plan,
        &case.fixture.baseline_plan,
    )?;
    Ok(case)
}

// Same signing construction as the independent codec fixture, applied to this
// case's original File-backed E3 source; no MemoryCas replaces the source owner.
fn longitudinal_evidence(
    bundle: &IndependentEvaluationBundleV1,
    roles: &[MetricRoleContractV2],
) -> TestResult<(
    SignedEvaluationEvidenceV1,
    StoredQualificationTimingV1,
    LearningEvidenceVerifierV1,
)> {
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
    let roles_by_signer = [
        LearningEvidenceRoleV1::Generator,
        LearningEvidenceRoleV1::Evaluator,
        LearningEvidenceRoleV1::Observer,
    ];
    let signers = principals
        .iter()
        .zip(keys.iter())
        .zip(roles_by_signer.iter())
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
    })?;
    let sign = |index: usize, payload: &[u8], issued_at: u64| {
        let mut value = SignedLearningEvidenceV1 {
            evidence_id: id(&format!("publication-test-evidence-{index}")),
            principal_id: principals[index].principal_id.clone(),
            role: roles_by_signer[index],
            trust_digest: verifier.trust_digest(),
            scope_digest: scope,
            objective_digest: bundle.objective_digest,
            authority_epoch: 7,
            issued_at,
            expires_at: 90,
            payload_digest: Digest32::of_bytes(payload),
            signature: [0; 64],
        };
        value.signature = keys[index].sign(&value.signing_bytes()).to_bytes();
        value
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
        observer: sign(/*index*/ 2, b"template", /*issued_at*/ 45),
    };
    timing.observer = sign(
        /*index*/ 2,
        &crate::future_window_signing_payload_v1(
            bundle, &timing, /*minimum_window_micros*/ 10,
        )?,
        /*issued_at*/ 45,
    );
    let evaluated = crate::longitudinal_evaluation_signing_payload_v3(
        bundle, roles, &timing, /*minimum_window_micros*/ 10,
    )?;
    let evidence = SignedEvaluationEvidenceV1 {
        generator_plan: sign(
            /*index*/ 0,
            bundle.frozen_plan.plan_digest.as_array(),
            /*issued_at*/ 10,
        ),
        evaluator_bundle: sign(/*index*/ 1, &evaluated, /*issued_at*/ 50),
    };
    Ok((
        evidence,
        StoredQualificationTimingV1::SystemLongitudinal {
            timing,
            minimum_window_micros: 10,
        },
        verifier,
    ))
}
