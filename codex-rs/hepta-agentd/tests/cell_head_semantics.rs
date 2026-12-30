//! Real owner integration; synthetic numeric controls, not learning-quality evidence.
#[path = "support/cell_head_publication_fixture.rs"]
mod cell_support;
#[path = "support/terminal_publication_owner.rs"]
mod support;
#[path = "support/cell_head_semantic_selection.rs"]
mod selection_support;
#[path = "support/cell_head_semantic_fixture.rs"]
mod semantic_support;

use codex_hepta_agentd::*;
use codex_hepta_learning_artifacts::*;
use codex_hepta_neuron::*;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;

use cell_support::digest;
use cell_support::id;
use semantic_support::Q;
use semantic_support::SemanticFixture;
use support::FixtureValue;

const RECORD: &str = "artifact:semantics-8";

#[test]
fn selected_actual_head_reanchors_current_generation_without_retagging_statistics() {
    let mut fixture = SemanticFixture::new(/*canonical_profile*/ true);
    let old_digest = fixture.original_statistics.digest().fixture();
    let record = fixture.declare().fixture();
    let request = fixture.publish_record(&record, RECORD);
    let mut loaded = fixture.load_record(RECORD).fixture();
    pretty_assertions::assert_eq!(loaded.authority(), AuthorityPosture::DENY_ALL);
    let batch = cell_support::batch(fixture.candidate.head());
    let declaration = fixture.resolve(&mut loaded, RECORD, &batch).fixture();
    let expected_prior = AnchoredHeadPriorV1::from_cell_head(fixture.candidate.head(),
        declaration.contract.action_ids.clone(), Q).fixture();
    pretty_assertions::assert_eq!(declaration.semantic_owner_record_digest, Digest32::of_bytes(record.payload()));
    pretty_assertions::assert_eq!(declaration.source_head_digest, fixture.candidate.head().head_digest());
    pretty_assertions::assert_eq!(declaration.contract.generation.get(), 8);
    pretty_assertions::assert_eq!(fixture.bundles.current().fixture().identity.generation.get(), 1);
    pretty_assertions::assert_eq!(declaration.contract.prior_digest, expected_prior.digest());
    assert_ne!(declaration.contract.prior_digest, fixture.original_statistics.contract().prior_digest);
    pretty_assertions::assert_eq!(fixture.original_statistics.contract().generation.get(), 7);
    pretty_assertions::assert_eq!(fixture.original_statistics.digest().fixture(), old_digest);
    assert!(matches!(
        propose_cell_head_ridge_v1(fixture.candidate.head(), &declaration,
            &fixture.original_statistics, Q, 8 * Q as u64),
        Err(CellHeadRidgeErrorV1::ContractMismatch)
    ));
    assert!(fixture.artifacts.acknowledged_publication_receipt(&request).fixture().is_some());
}

#[test]
fn existing_rows_and_units_cannot_be_relabelled_by_a_new_record() {
    let mut fixture = SemanticFixture::new(/*canonical_profile*/ true);
    let mut actions = fixture.candidate.declaration().contract.action_ids.clone();
    actions.reverse();
    assert!(matches!(PreparedCellHeadSemanticRecordV1::declare(&fixture.artifacts,
        &fixture.bundles, &mut fixture.head, id("fixture:producer"), actions, Q, /*now*/ 50),
        Err(CellHeadSemanticErrorV1::Binding("published head has different declared semantics"))));
    let mut legacy = SemanticFixture::new(/*canonical_profile*/ false);
    assert!(matches!(legacy.declare(),
        Err(CellHeadSemanticErrorV1::Binding("published head has different declared semantics"))));
    pretty_assertions::assert_eq!(fixture.artifacts.registry().records().len(), 3);
    pretty_assertions::assert_eq!(legacy.artifacts.registry().records().len(), 3);
}

#[test]
fn next_published_head_requires_new_bundle_record_and_actual_new_prior() {
    let mut fixture = SemanticFixture::new(/*canonical_profile*/ true);
    let original_record = fixture.declare().fixture();
    fixture.publish_record(&original_record, RECORD);
    let mut old_loaded = fixture.load_record(RECORD).fixture();
    let batch = cell_support::batch(fixture.candidate.head());
    let declaration = fixture.resolve(&mut old_loaded, RECORD, &batch).fixture();
    let rows = [HeadTrainingRowV1 {
        sample_id: digest("fixture:next-observation"),
        features_q24: batch.feature_vector_q24().to_vec(), targets_q24: vec![Q, 0],
    }];
    let current_statistics = HeadStatisticsV1::from_rows(declaration.contract.clone(), &rows).fixture();
    let retained_digest = current_statistics.digest().fixture();
    let next = propose_cell_head_ridge_v1(fixture.candidate.head(), &declaration,
        &current_statistics, Q, 8 * Q as u64).fixture();
    pretty_assertions::assert_eq!(next.declaration().semantic_owner_record_digest, Digest32::of_bytes(original_record.payload()));
    fixture.install_next_head(next);
    let next_batch = cell_support::batch(fixture.candidate.head());
    assert!(matches!(fixture.resolve(&mut old_loaded, RECORD, &next_batch),
        Err(CellHeadSemanticErrorV1::Binding("current record differs"))));
    let next_record = fixture.declare().fixture();
    assert_ne!(next_record.payload(), original_record.payload());
    fixture.publish_record(&next_record, "artifact:semantics-9");
    let mut loaded = fixture.load_record("artifact:semantics-9").fixture();
    let resolved = fixture.resolve(&mut loaded, "artifact:semantics-9", &next_batch).fixture();
    pretty_assertions::assert_eq!(resolved.contract.generation.get(), 9);
    pretty_assertions::assert_eq!(fixture.bundles.current().fixture().identity.generation.get(), 2);
    pretty_assertions::assert_eq!(resolved.source_head_digest, fixture.candidate.head().head_digest());
    pretty_assertions::assert_eq!(resolved.contract.prior_digest, AnchoredHeadPriorV1::from_cell_head(
        fixture.candidate.head(), resolved.contract.action_ids.clone(), Q).fixture().digest());
    assert_ne!(resolved.contract.prior_digest, declaration.contract.prior_digest);
    pretty_assertions::assert_eq!(current_statistics.digest().fixture(), retained_digest);
    pretty_assertions::assert_eq!(current_statistics.contract().generation.get(), 8);
}

#[test]
fn semantic_record_cold_load_uses_reopened_real_artifact_owner() {
    let mut fixture = SemanticFixture::new(/*canonical_profile*/ true);
    let record = fixture.declare().fixture();
    let request = fixture.publish_record(&record, RECORD);
    let mut config = fixture.publication.config.clone();
    config.required_current_head = Some(request.signed_current_head);
    drop(fixture.artifacts);
    fixture.artifacts = LearningArtifactOwnerService::open(config).fixture();
    // The bundle CAS remains this process's original object; this deliberately
    // makes no claim of durable bundle recovery or runtime activation.
    let mut loaded = fixture.load_record(RECORD).fixture();
    let batch = cell_support::batch(fixture.candidate.head());
    pretty_assertions::assert_eq!(fixture.resolve(&mut loaded, RECORD, &batch).fixture().contract, *record.contract());
}

#[path = "cell_head_semantics/permission_tests.rs"]
mod permission_tests;
#[path = "cell_head_semantics/binding_tests.rs"]
mod binding_tests;

#[path = "cell_head_semantics/lifecycle_tests.rs"]
mod lifecycle_tests;
