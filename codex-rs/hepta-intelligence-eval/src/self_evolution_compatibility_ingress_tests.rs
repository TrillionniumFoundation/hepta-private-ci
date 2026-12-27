//! Both public profiles use actual signed observations and the authoritative
//! ledger fixture. Compatibility tokens never become root qualified tokens.
use super::*;
use crate::self_evolution_compatibility_v1 as compatibility;
use pretty_assertions::assert_eq;

fn policy(fixture: &Fixture) -> compatibility::SelfEvolutionSelectionPolicyV1 {
    compatibility::SelfEvolutionSelectionPolicyV1 {
        no_change_baseline_id: fixture.policy.no_change_baseline_id.clone(),
        no_change_baseline_digest: fixture.policy.no_change_baseline_digest,
        minimum_dataset_records: fixture.policy.minimum_dataset_records,
        minimum_future_window_micros: fixture.policy.minimum_future_window_micros,
    }
}

fn request(fixture: &Fixture) -> compatibility::SelfEvolutionSelectionRequestV1 {
    compatibility::SelfEvolutionSelectionRequestV1 {
        selection_id: fixture.request.selection_id.clone(),
        predecessor_id: fixture.request.predecessor_id.clone(),
        predecessor_generation: fixture.request.predecessor_generation,
        predecessor_artifact_digest: fixture.request.predecessor_artifact_digest,
        candidate_id: fixture.request.candidate_id.clone(),
        candidate_generation: fixture.request.candidate_generation,
        candidate_artifact_digest: fixture.request.candidate_artifact_digest,
    }
}

fn prepare(
    fixture: &Fixture,
) -> Result<
    compatibility::PreparedSelfEvolutionSelectionV1,
    compatibility::SelfEvolutionSelectionError,
> {
    compatibility::prepare_self_evolution_selection_v1(
        &policy(fixture),
        request(fixture),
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

fn prepare_product(
    fixture: &Fixture,
    request: compatibility::SelfEvolutionSelectionRequestV1,
    binding: &SignedLearningEvidenceV1,
) -> Result<
    compatibility::PreparedSelfEvolutionSelectionV1,
    compatibility::SelfEvolutionSelectionError,
> {
    compatibility::prepare_self_evolution_product_selection_v1(
        &fixture.qualification,
        binding,
        &policy(fixture),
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

#[test]
fn historical_public_preparation_selects_and_rolls_back_without_a_qualification() {
    let fixture = Fixture::new(digest("compatibility-publication"));
    let policy = policy(&fixture);
    let request = request(&fixture);
    drop(fixture.qualification);
    let prepared = compatibility::prepare_self_evolution_selection_v1(
        &policy,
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
    .unwrap();
    assert_eq!(prepared.receipt().product_qualification_binding, None);
    assert_eq!(
        prepared.receipt().dataset_digest,
        fixture.dataset.snapshot.dataset_digest
    );
    let payload = compatibility::selection_signing_payload_v1(prepared.receipt()).unwrap();
    let selector = fixture.signers.sign(
        /*signer*/ 3,
        LearningEvidenceRoleV1::Selector,
        /*issued_at*/ 70,
        &payload,
    );
    let selected = compatibility::admit_self_evolution_selection_v1(
        prepared,
        &selector,
        &fixture.signers.verifier,
        /*now*/ 70,
    )
    .unwrap();
    assert_eq!(selected.receipt().authority, AuthorityPosture::DENY_ALL);
    assert_eq!(
        selected.require_product_qualification(),
        Err(compatibility::SelfEvolutionSelectionError::CanonicalQualificationRequired)
    );
    assert!(
        selected
            .revalidate_current(&fixture.signers.verifier, /*now*/ 70)
            .is_ok()
    );
    assert!(selected.validate_at(/*now*/ 69).is_err());
    assert!(selected.validate_at(/*now*/ 100).is_err());

    let regression = digest("compatibility-regression");
    let rollback_payload =
        compatibility::rollback_signing_payload_v1(&selected, regression).unwrap();
    let evaluator = fixture.signers.sign(
        /*signer*/ 1,
        LearningEvidenceRoleV1::Evaluator,
        /*issued_at*/ 71,
        &rollback_payload,
    );
    let rollback = compatibility::admit_self_evolution_rollback_v1(
        &selected,
        regression,
        &evaluator,
        &fixture.signers.verifier,
        /*now*/ 71,
    )
    .unwrap();
    assert_eq!(
        rollback.rollback_generation(),
        Generation::new(/*value*/ 9).unwrap()
    );
    assert_eq!(
        rollback.selection().selection_digest(),
        selected.selection_digest()
    );
    assert!(
        rollback
            .revalidate_current(&fixture.signers.verifier, /*now*/ 71)
            .is_ok()
    );
}

#[test]
fn ordinary_profiles_require_their_own_authentic_selector_payload() {
    let fixture = Fixture::new(digest("ordinary-profile-publication"));
    let historical = prepare(&fixture).unwrap();
    let qualified = fixture.prepare().unwrap();
    let historical_payload =
        compatibility::selection_signing_payload_v1(historical.receipt()).unwrap();
    let qualified_payload = selection_signing_payload_v2(qualified.receipt()).unwrap();
    assert_ne!(historical_payload, qualified_payload);
    let historical_selector = fixture.signers.sign(
        /*signer*/ 3,
        LearningEvidenceRoleV1::Selector,
        /*issued_at*/ 70,
        &historical_payload,
    );
    let qualified_selector = fixture.signers.sign(
        /*signer*/ 3,
        LearningEvidenceRoleV1::Selector,
        /*issued_at*/ 70,
        &qualified_payload,
    );
    assert!(matches!(
        compatibility::admit_self_evolution_selection_v1(
            historical.clone(),
            &qualified_selector,
            &fixture.signers.verifier,
            /*now*/ 70,
        ),
        Err(compatibility::SelfEvolutionSelectionError::Evidence(_))
    ));
    assert!(matches!(
        admit_self_evolution_selection_v1(
            qualified.clone(),
            &historical_selector,
            &fixture.signers.verifier,
            /*now*/ 70,
        ),
        Err(SelfEvolutionSelectionError::Evidence(_))
    ));
    assert!(
        compatibility::admit_self_evolution_selection_v1(
            historical,
            &historical_selector,
            &fixture.signers.verifier,
            /*now*/ 70,
        )
        .is_ok()
    );
    assert!(
        admit_self_evolution_selection_v1(
            qualified,
            &qualified_selector,
            &fixture.signers.verifier,
            /*now*/ 70,
        )
        .is_ok()
    );
}

#[test]
fn historical_product_binding_and_current_v3_remain_distinct_successful_profiles() {
    let fixture = Fixture::new(digest("product-profile-publication"));
    let request = request(&fixture);
    let binding_payload =
        compatibility::product_candidate_binding_payload_v1(&request, &fixture.qualification)
            .unwrap();
    assert_eq!(
        binding_payload,
        product_candidate_binding_payload_v1(&fixture.request, &fixture.qualification).unwrap()
    );
    let binding = fixture.signers.sign(
        /*signer*/ 1,
        LearningEvidenceRoleV1::Evaluator,
        /*issued_at*/ 70,
        &binding_payload,
    );
    let historical = prepare_product(&fixture, request, &binding).unwrap();
    let current = prepare_self_evolution_product_selection_v1(
        &fixture.qualification,
        &binding,
        &fixture.policy,
        fixture.request.clone(),
        fixture.bundle.clone(),
        fixture.roles.clone(),
        &fixture.evidence,
        &fixture.timing,
        &fixture.dataset,
        &fixture.ledger,
        &fixture.signers.verifier,
        /*now*/ 70,
    )
    .unwrap();
    let historical_payload =
        compatibility::selection_signing_payload_v1(historical.receipt()).unwrap();
    let current_payload = selection_signing_payload_v3(current.receipt()).unwrap();
    assert_ne!(historical_payload, current_payload);
    let historical_selector = fixture.signers.sign(
        /*signer*/ 3,
        LearningEvidenceRoleV1::Selector,
        /*issued_at*/ 70,
        &historical_payload,
    );
    let current_selector = fixture.signers.sign(
        /*signer*/ 3,
        LearningEvidenceRoleV1::Selector,
        /*issued_at*/ 70,
        &current_payload,
    );
    assert!(matches!(
        compatibility::admit_self_evolution_selection_v1(
            historical.clone(),
            &current_selector,
            &fixture.signers.verifier,
            /*now*/ 70,
        ),
        Err(compatibility::SelfEvolutionSelectionError::Evidence(_))
    ));
    assert!(matches!(
        admit_self_evolution_selection_v1(
            current.clone(),
            &historical_selector,
            &fixture.signers.verifier,
            /*now*/ 70,
        ),
        Err(SelfEvolutionSelectionError::Evidence(_))
    ));
    let historical = compatibility::admit_self_evolution_selection_v1(
        historical,
        &historical_selector,
        &fixture.signers.verifier,
        /*now*/ 70,
    )
    .unwrap();
    let current = admit_self_evolution_selection_v1(
        current,
        &current_selector,
        &fixture.signers.verifier,
        /*now*/ 70,
    )
    .unwrap();
    assert!(historical.require_product_qualification().is_ok());
    assert!(current.require_product_qualification().is_ok());
    assert_ne!(historical.selection_digest(), current.selection_digest());
}

#[test]
fn compatibility_still_requires_original_dataset_generation_and_candidate_binding() {
    let fixture = Fixture::new(digest("compatibility-original-guards"));
    let mut wrong_bundle = fixture.bundle.clone();
    wrong_bundle.dataset_digest = digest("different-authoritative-dataset");
    assert!(matches!(
        compatibility::prepare_self_evolution_selection_v1(
            &policy(&fixture),
            request(&fixture),
            wrong_bundle,
            fixture.roles.clone(),
            &fixture.evidence,
            &fixture.timing,
            &fixture.dataset,
            &fixture.ledger,
            &fixture.signers.verifier,
            /*now*/ 70,
        ),
        Err(compatibility::SelfEvolutionSelectionError::BindingMismatch)
    ));
    let mut wrong_generation = request(&fixture);
    wrong_generation.candidate_generation = Generation::new(/*value*/ 9).unwrap();
    assert!(matches!(
        compatibility::prepare_self_evolution_selection_v1(
            &policy(&fixture),
            wrong_generation,
            fixture.bundle.clone(),
            fixture.roles.clone(),
            &fixture.evidence,
            &fixture.timing,
            &fixture.dataset,
            &fixture.ledger,
            &fixture.signers.verifier,
            /*now*/ 70,
        ),
        Err(compatibility::SelfEvolutionSelectionError::GenerationMismatch)
    ));
    let original = request(&fixture);
    let binding_payload =
        compatibility::product_candidate_binding_payload_v1(&original, &fixture.qualification)
            .unwrap();
    let binding = fixture.signers.sign(
        /*signer*/ 1,
        LearningEvidenceRoleV1::Evaluator,
        /*issued_at*/ 70,
        &binding_payload,
    );
    let mut other_bytes = original;
    other_bytes.candidate_artifact_digest = digest("other-candidate-bytes");
    assert!(matches!(
        prepare_product(&fixture, other_bytes, &binding),
        Err(compatibility::SelfEvolutionSelectionError::Evidence(_))
    ));
    assert!(prepare(&fixture).is_ok());
}
