use super::*;
use pretty_assertions::assert_eq;
use std::io::Seek;
use std::io::SeekFrom;

fn candidate_model() -> Vec<u8> {
    let mut model = MODEL.to_vec();
    model[32] ^= 0x80;
    model[1448..1456].copy_from_slice(&0x3fe0_0000_0000_0000_u64.to_le_bytes());
    model
}

// These tests use the original structural worker-return fixtures. They invoke
// no worker, HIA migration, selection or model adoption.
#[test]
fn prior_source_captures_original_full_state_without_writes_and_reopens_identically() {
    let fixture = Fixture::new();
    let mut journal = open(&fixture);
    let receipt = seed(&mut journal);
    let model = candidate_model();
    checked(journal.file.seek(SeekFrom::Start(7)));
    let before = (
        journal_bytes(&mut journal),
        checked(journal.witness.current()),
        checked(journal.snapshot(&scope("run1"))),
    );
    let source = checked(journal.prepare_gaussian_prior_source(
        &scope("run1"),
        &id("seed"),
        receipt.semantic_digest(),
        id("prior-edit"),
        &model,
        checked(Generation::new(/*value*/ 16)),
    ));
    assert_eq!(source.migration_operation_id(), &id("prior-edit"));
    assert_eq!(source.observed_source().current.receipt, receipt);
    assert_eq!(source.observed_source().predecessor, None);
    assert_eq!(&source.numeric_request().as_bytes()[64..1776], MODEL);
    assert_eq!(
        &source.numeric_request().as_bytes()[1776..3488],
        model.as_slice()
    );
    assert_eq!(&source.numeric_request().as_bytes()[3488..], SEED);
    assert_eq!(
        source.numeric_request().identity().observation_clock_micros,
        10
    );
    assert_eq!(source.numeric_request().identity().old_generation, 7);
    assert_eq!(source.numeric_request().identity().target_generation, 16);
    assert_eq!(source.numeric_request().identity().cursor, 0);
    assert_eq!(checked(journal.file.stream_position()), 7);
    assert_eq!(
        (
            journal_bytes(&mut journal),
            checked(journal.witness.current()),
            checked(journal.snapshot(&scope("run1"))),
        ),
        before
    );
    drop(journal);
    let mut journal = open(&fixture);
    assert_eq!(
        checked(journal.prepare_gaussian_prior_source(
            &scope("run1"),
            &id("seed"),
            receipt.semantic_digest(),
            id("prior-edit"),
            &model,
            checked(Generation::new(/*value*/ 16)),
        )),
        source
    );

    let dispatch = checked(journal.admit_gaussian(
        input(
            "first",
            CellGaussianTransitionV1::Observe(GaussianPairwiseObservationV1::Negative),
        ),
        || 21,
    ));
    let admission = dispatch.admission();
    checked(journal.record_gaussian_return(
        &scope("run1"),
        &id("first"),
        admission.semantic_digest(),
        first_return_fixture(admission, /*completed*/ 22),
        /*now_micros*/ 23,
    ));
    let advanced = (
        journal_bytes(&mut journal),
        checked(journal.witness.current()),
    );
    assert_eq!(
        journal.prepare_gaussian_prior_source(
            &scope("run1"),
            &id("seed"),
            receipt.semantic_digest(),
            id("prior-edit"),
            &model,
            checked(Generation::new(/*value*/ 16)),
        ),
        Err(CellExecutionError::OperationConflict)
    );
    assert_eq!(
        (
            journal_bytes(&mut journal),
            checked(journal.witness.current())
        ),
        advanced
    );
}

#[test]
fn prior_source_rejects_identity_candidate_and_pending_conflicts_without_persistence() {
    let fixture = Fixture::new();
    let mut journal = open(&fixture);
    let receipt = seed(&mut journal);
    let model = candidate_model();
    let before = (
        journal_bytes(&mut journal),
        checked(journal.witness.current()),
    );
    assert_eq!(
        journal.prepare_gaussian_prior_source(
            &scope("run1"),
            &id("seed"),
            d("different-request"),
            id("prior-edit"),
            &model,
            checked(Generation::new(/*value*/ 8)),
        ),
        Err(CellExecutionError::OperationConflict)
    );
    assert_eq!(
        journal.prepare_gaussian_prior_source(
            &scope("run1"),
            &id("seed"),
            receipt.semantic_digest(),
            id("seed"),
            &model,
            checked(Generation::new(/*value*/ 8)),
        ),
        Err(CellExecutionError::InvalidInput)
    );
    let mut reused_tag = model.clone();
    reused_tag[32..64].copy_from_slice(&MODEL[32..64]);
    let mut dynamics = model.clone();
    dynamics[128] ^= 1;
    for candidate in [&reused_tag, &dynamics] {
        assert_eq!(
            journal.prepare_gaussian_prior_source(
                &scope("run1"),
                &id("seed"),
                receipt.semantic_digest(),
                id("prior-edit"),
                candidate,
                checked(Generation::new(/*value*/ 8)),
            ),
            Err(CellExecutionError::StateTransitionRejected)
        );
    }
    assert_eq!(
        journal.prepare_gaussian_prior_source(
            &scope("run1"),
            &id("seed"),
            receipt.semantic_digest(),
            id("prior-edit"),
            &model,
            checked(Generation::new(/*value*/ 7)),
        ),
        Err(CellExecutionError::StateTransitionRejected)
    );
    assert!(journal.healthy);
    assert_eq!(
        (
            journal_bytes(&mut journal),
            checked(journal.witness.current())
        ),
        before
    );
    drop(checked(journal.admit_gaussian(
        input(
            "pending",
            CellGaussianTransitionV1::Observe(GaussianPairwiseObservationV1::Negative),
        ),
        || 21,
    )));
    let pending = (
        journal_bytes(&mut journal),
        checked(journal.witness.current()),
    );
    assert_eq!(
        journal.prepare_gaussian_prior_source(
            &scope("run1"),
            &id("seed"),
            receipt.semantic_digest(),
            id("prior-edit"),
            &model,
            checked(Generation::new(/*value*/ 8)),
        ),
        Err(CellExecutionError::InferencePending)
    );
    assert_eq!(
        (
            journal_bytes(&mut journal),
            checked(journal.witness.current())
        ),
        pending
    );
}
