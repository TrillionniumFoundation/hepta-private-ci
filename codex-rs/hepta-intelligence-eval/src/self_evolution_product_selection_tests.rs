//! Product binding checks reuse the current runner-generated sealed fixture.
use super::*;
use pretty_assertions::assert_eq;

fn prepare_product(
    fixture: &Fixture,
    request: SelfEvolutionSelectionRequestV1,
    binding: &SignedLearningEvidenceV1,
) -> Result<PreparedSelfEvolutionSelectionV1, SelfEvolutionSelectionError> {
    prepare_self_evolution_product_selection_v1(
        &fixture.qualification,
        binding,
        &fixture.policy,
        request,
        fixture.bundle.clone(),
        fixture.roles.clone(),
        &fixture.evidence,
        &fixture.timing,
        &fixture.dataset,
        &fixture.ledger,
        &fixture.signers.verifier,
        /*now*/ 70,
    )
}

fn binding(fixture: &Fixture) -> SignedLearningEvidenceV1 {
    fixture.signers.sign(
        /*signer*/ 1,
        LearningEvidenceRoleV1::Evaluator,
        /*issued_at*/ 70,
        &product_candidate_binding_payload_v1(&fixture.request, &fixture.qualification).unwrap(),
    )
}

fn selector(fixture: &Fixture, payload: &[u8]) -> SignedLearningEvidenceV1 {
    fixture.signers.sign(
        /*signer*/ 3,
        LearningEvidenceRoleV1::Selector,
        /*issued_at*/ 70,
        payload,
    )
}

#[test]
fn product_preparation_uses_sealed_current_qualification_and_explicit_v3() {
    let fixture = Fixture::new(digest("product-publication"));
    let prepared = prepare_product(&fixture, fixture.request.clone(), &binding(&fixture)).unwrap();
    let payload = selection_signing_payload_v3(prepared.receipt()).unwrap();
    let signed = selector(&fixture, &payload);
    let selected = admit_self_evolution_selection_v1(
        prepared,
        &signed,
        &fixture.signers.verifier,
        /*now*/ 70,
    )
    .unwrap();
    assert!(selected.require_product_qualification().is_ok());
    assert_eq!(
        selected.receipt().qualification_evidence_digest,
        fixture.qualification.evidence_digest
    );
    assert_eq!(
        selected.receipt().qualification_publication_digest,
        fixture.qualification.publication_digest
    );
    assert!(
        selected
            .revalidate_current(&fixture.signers.verifier, /*now*/ 70)
            .is_ok()
    );
    assert!(selected.validate_at(/*now*/ 99).is_ok());
    assert!(selected.validate_at(/*now*/ 69).is_err());
    assert!(selected.validate_at(/*now*/ 100).is_err());
}

#[test]
fn current_v2_signature_cannot_admit_the_new_product_bound_profile() {
    let fixture = Fixture::new(digest("product-publication"));
    let prepared = prepare_product(&fixture, fixture.request.clone(), &binding(&fixture)).unwrap();
    let signed = selector(
        &fixture,
        &selection_signing_payload_v2(prepared.receipt()).unwrap(),
    );
    assert!(
        admit_self_evolution_selection_v1(
            prepared,
            &signed,
            &fixture.signers.verifier,
            /*now*/ 70,
        )
        .is_err()
    );
    let ordinary = fixture.prepare().unwrap();
    let signed = selector(
        &fixture,
        &selection_signing_payload_v2(ordinary.receipt()).unwrap(),
    );
    let selected = admit_self_evolution_selection_v1(
        ordinary,
        &signed,
        &fixture.signers.verifier,
        /*now*/ 70,
    )
    .unwrap();
    assert_eq!(
        selected.require_product_qualification(),
        Err(SelfEvolutionSelectionError::CanonicalQualificationRequired)
    );
    assert!(
        selected
            .revalidate_current(&fixture.signers.verifier, /*now*/ 70)
            .is_ok()
    );
}

#[test]
fn candidate_binding_tracks_actual_requested_bytes_and_evaluator_role() {
    let fixture = Fixture::new(digest("product-publication"));
    let original = binding(&fixture);
    let mut changed = fixture.request.clone();
    changed.candidate_artifact_digest = digest("other-candidate-bytes");
    assert!(prepare_product(&fixture, changed, &original).is_err());
    let wrong_role = fixture.signers.sign(
        /*signer*/ 0,
        LearningEvidenceRoleV1::Generator,
        /*issued_at*/ 70,
        &product_candidate_binding_payload_v1(&fixture.request, &fixture.qualification).unwrap(),
    );
    assert!(prepare_product(&fixture, fixture.request.clone(), &wrong_role).is_err());
    assert!(prepare_product(&fixture, fixture.request.clone(), &original).is_ok());
}

#[test]
fn v3_commits_retained_material_while_original_v1_v2_bytes_stay_stable() {
    let fixture = Fixture::new(digest("product-publication"));
    let prepared = prepare_product(&fixture, fixture.request.clone(), &binding(&fixture)).unwrap();
    let receipt = prepared.receipt();
    let v1 = selection_signing_payload_v1(receipt).unwrap();
    let v2 = selection_signing_payload_v2(receipt).unwrap();
    let v3 = selection_signing_payload_v3(receipt).unwrap();
    let mut changed = receipt.clone();
    changed
        .product_qualification_binding
        .as_mut()
        .unwrap()
        .candidate_binding_evidence_digest = digest("other-binding");
    assert_ne!(selection_signing_payload_v3(&changed).unwrap(), v3);
    assert_eq!(selection_signing_payload_v1(&changed).unwrap(), v1);
    assert_eq!(selection_signing_payload_v2(&changed).unwrap(), v2);
    let mut changed = receipt.clone();
    changed
        .product_qualification_binding
        .as_mut()
        .unwrap()
        .temporal_execution_digest = digest("other-execution");
    assert_ne!(selection_signing_payload_v3(&changed).unwrap(), v3);
    let mut changed = receipt.clone();
    changed
        .product_qualification_binding
        .as_mut()
        .unwrap()
        .qualification_publication_digest = digest("other-publication");
    assert_eq!(
        selection_signing_payload_v3(&changed),
        Err(SelfEvolutionSelectionError::BindingMismatch)
    );
    let mut changed = receipt.clone();
    changed.product_qualification_binding = None;
    assert_eq!(
        selection_signing_payload_v3(&changed),
        Err(SelfEvolutionSelectionError::CanonicalQualificationRequired)
    );
}

#[test]
fn product_admission_requires_actual_retained_evaluator_and_qualification() {
    let fixture = Fixture::new(digest("product-publication"));
    let prepared = prepare_product(&fixture, fixture.request.clone(), &binding(&fixture)).unwrap();
    let signed = selector(
        &fixture,
        &selection_signing_payload_v3(prepared.receipt()).unwrap(),
    );
    let mut missing_binding = prepared.clone();
    missing_binding.candidate_binding = None;
    assert!(matches!(
        admit_self_evolution_selection_v1(
            missing_binding,
            &signed,
            &fixture.signers.verifier,
            /*now*/ 70,
        ),
        Err(SelfEvolutionSelectionError::CanonicalQualificationRequired)
    ));
    let mut missing_qualification = prepared.clone();
    missing_qualification.product_qualification = None;
    assert!(matches!(
        admit_self_evolution_selection_v1(
            missing_qualification,
            &signed,
            &fixture.signers.verifier,
            /*now*/ 70,
        ),
        Err(SelfEvolutionSelectionError::CanonicalQualificationRequired)
    ));
    let mut changed = prepared;
    changed
        .product_qualification
        .as_mut()
        .unwrap()
        .publication_digest = digest("different-publication");
    assert!(
        admit_self_evolution_selection_v1(
            changed,
            &signed,
            &fixture.signers.verifier,
            /*now*/ 70,
        )
        .is_err()
    );
}
