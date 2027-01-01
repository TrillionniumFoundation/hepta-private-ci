//! Reuse the original signed product fixtures; this is verification qualification,
//! not a live owner admission, external outcome or candidate adoption.

use super::*;
use pretty_assertions::assert_eq;

#[test]
fn read_only_verification_matches_original_committed_update_and_no_change() {
    let fixture = Fixture::new(/*evaluator_controller_collision*/ false);
    for request in [fixture.request(), fixture.no_change_request()] {
        let mut writer = writer();
        let before = writer.record_count().expect("record count");
        let verified = verify_authenticated_parameter_plasticity_request_v1(
            request.clone(),
            &fixture.verifier,
            /*now*/ 50,
        )
        .expect("original complete verification");
        assert_eq!(writer.record_count().expect("unchanged count"), before);
        let mut anchor = AnchorCommitter {
            accept: true,
            ..AnchorCommitter::default()
        };
        let receipt = propose_authenticated_parameter_plasticity_v1(
            request,
            &fixture.verifier,
            &mut writer,
            &mut anchor,
            /*now*/ 50,
        )
        .expect("same original append and independent anchor");
        assert_eq!(verified.proposal(), &receipt.proposal);
        assert_eq!(writer.record_count().expect("committed count"), before + 1);
    }
}

#[test]
fn read_only_verification_rejects_each_original_signature_tamper_and_expiry() {
    let fixture = Fixture::new(/*evaluator_controller_collision*/ false);
    let original = fixture.request();
    let mut changed = Vec::new();
    let mut request = original.clone();
    request.generator_attestation.signature[0] ^= 1;
    changed.push(request);
    let mut request = original.clone();
    request.admission_attestation.signature[0] ^= 1;
    changed.push(request);
    let mut request = original.clone();
    request.coverage_attestation.signature[0] ^= 1;
    changed.push(request);
    let mut request = original.clone();
    request.evaluations[0].evidence.generator_plan.signature[0] ^= 1;
    changed.push(request);
    let mut request = original.clone();
    request.evaluations[0].evidence.evaluator_bundle.signature[0] ^= 1;
    changed.push(request);
    let mut request = fixture.no_change_request();
    request
        .no_change_attestation
        .as_mut()
        .expect("terminal evidence")
        .signature[0] ^= 1;
    changed.push(request);
    for request in changed {
        assert!(
            verify_authenticated_parameter_plasticity_request_v1(
                request,
                &fixture.verifier,
                /*now*/ 50,
            )
            .is_err()
        );
    }
    assert!(
        verify_authenticated_parameter_plasticity_request_v1(
            original,
            &fixture.verifier,
            /*now*/ 91,
        )
        .is_err()
    );
}

#[test]
fn previously_verified_request_requires_current_trust_and_independent_roles() {
    let mut fixture = Fixture::new(/*evaluator_controller_collision*/ false);
    let old_request = fixture.request();
    verify_authenticated_parameter_plasticity_request_v1(
        old_request.clone(),
        &fixture.verifier,
        /*now*/ 50,
    )
    .expect("original live evidence");
    let live = LearningEvidenceVerifierV1::new(LearningEvidenceTrustV1 {
        scope_digest: digest("plasticity-scope"),
        objective_digest: digest("plasticity-objective"),
        authority_epoch: 7,
        signers: fixture
            .principals
            .iter()
            .zip(&fixture.keys)
            .enumerate()
            .map(|(index, (principal, key))| TrustedLearningSignerV1 {
                principal: principal.clone(),
                controller_id: id(&format!("plasticity-controller-{index}")),
                verifying_key: key.verifying_key().to_bytes(),
                roles: vec![match index {
                    0 => LearningEvidenceRoleV1::Generator,
                    1 => LearningEvidenceRoleV1::Observer,
                    _ => LearningEvidenceRoleV1::Evaluator,
                }],
                revoked_at: Some(51),
            })
            .collect(),
    })
    .expect("new current trust");
    assert!(
        verify_authenticated_parameter_plasticity_request_v1(old_request, &live, /*now*/ 52,)
            .is_err()
    );
    fixture.verifier = live;
    assert!(
        verify_authenticated_parameter_plasticity_request_v1(
            fixture.request(),
            &fixture.verifier,
            /*now*/ 52,
        )
        .is_err()
    );
    for controller in [0, 1] {
        let colliding = Fixture::new_with_evaluator_controller(Some(controller));
        assert!(
            verify_authenticated_parameter_plasticity_request_v1(
                colliding.request(),
                &colliding.verifier,
                /*now*/ 50,
            )
            .is_err()
        );
    }
}
