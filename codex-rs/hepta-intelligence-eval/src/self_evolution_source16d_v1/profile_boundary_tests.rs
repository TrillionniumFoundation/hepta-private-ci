//! Wire-profile regression; these public receipt bytes confer no authority.
use super::*;

#[test]
fn source_two_digest_v2_is_not_current_optional_product_binding() {
    let source = receipt();
    let original = selection_signing_payload_v2(&source)
        .unwrap_or_else(|error| panic!("source payload: {error:?}"));
    let mut current = crate::SelfEvolutionSelectionReceiptV1 {
        product_qualification_binding: None,
        selection_id: source.selection_id.clone(),
        objective_digest: source.objective_digest,
        predecessor_id: source.predecessor_id.clone(),
        predecessor_generation: source.predecessor_generation,
        predecessor_artifact_digest: source.predecessor_artifact_digest,
        candidate_id: source.candidate_id.clone(),
        candidate_generation: source.candidate_generation,
        candidate_artifact_digest: source.candidate_artifact_digest,
        no_change_baseline_id: source.no_change_baseline_id.clone(),
        no_change_baseline_digest: source.no_change_baseline_digest,
        dataset_digest: source.dataset_digest,
        ledger_head_digest: source.ledger_head_digest,
        evaluation_evidence_digest: source.evaluation_evidence_digest,
        evaluation_authentication_digest: source.evaluation_authentication_digest,
        evaluation_trust_digest: source.evaluation_trust_digest,
        frozen_plan_digest: source.frozen_plan_digest,
        minimum_dataset_records: source.minimum_dataset_records,
        minimum_future_window_micros: source.minimum_future_window_micros,
        authority: source.authority,
    };
    let compatibility = crate::selection_signing_payload_v1(&current)
        .unwrap_or_else(|error| panic!("current compatibility payload: {error:?}"));
    current.product_qualification_binding = Some(crate::ProductSelfEvolutionSelectionBindingV1 {
        qualification_evidence_digest: source.qualification_evidence_digest,
        qualification_publication_digest: source.qualification_publication_digest,
        temporal_execution_digest: digest("current-temporal-execution"),
        candidate_binding_evidence_digest: digest("current-candidate-binding"),
    });
    let current_product = crate::selection_signing_payload_v1(&current)
        .unwrap_or_else(|error| panic!("current product payload: {error:?}"));
    assert!(original.starts_with(b"hepta.intelligence-eval.self-evolution-selection.v2\0"));
    assert!(current_product.starts_with(b"hepta.intelligence-eval.self-evolution-selection.v2\0"));
    assert_ne!(original, compatibility);
    assert_ne!(original, current_product);
    assert_eq!(
        original,
        crate::selection_signing_payload_v2(&source)
            .unwrap_or_else(|error| panic!("explicit source export: {error:?}"))
    );
    let mut changed = source.clone();
    changed.qualification_publication_digest = digest("different-source-publication");
    assert_ne!(
        original,
        selection_signing_payload_v2(&changed)
            .unwrap_or_else(|error| panic!("changed source payload: {error:?}"))
    );
}
