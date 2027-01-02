//! Structural original-File tests, not fresh worker/clock/adoption evidence.
use super::*;
use crate::cell_gaussian_checkpoint::GaussianMigrationCheckpointInputV1;
use pretty_assertions::assert_eq;

type TestResult = Result<(), Box<dyn std::error::Error>>;

#[test]
fn original_seed_and_observe_replay_the_complete_private_lineage() -> TestResult {
    let fixture = Fixture::new();
    let mut journal = open(&fixture);
    seed(&mut journal);
    let initial = journal
        .owner
        .gaussian_lineage(&scope("run1"))?
        .ok_or("missing seed lineage")?
        .clone();
    let dispatch = journal.admit_gaussian(
        input(
            "first-lineage",
            CellGaussianTransitionV1::Observe(GaussianPairwiseObservationV1::Negative),
        ),
        || 21,
    )?;
    let admission = dispatch.admission();
    let returned = first_return_fixture(admission, /*completed*/ 22);
    journal.record_gaussian_return(
        &scope("run1"),
        &id("first-lineage"),
        admission.semantic_digest(),
        returned,
        /*now_micros*/ 23,
    )?;
    let observed = journal
        .owner
        .gaussian_lineage(&scope("run1"))?
        .ok_or("missing observe lineage")?
        .clone();
    assert_eq!(observed.root_checkpoint(), initial.root_checkpoint());
    assert_eq!(observed.edits(), 0);
    assert_ne!(observed, initial);
    let snapshot = journal.snapshot(&scope("run1"))?;
    drop(journal);
    let journal = open(&fixture);
    assert_eq!(journal.snapshot(&scope("run1"))?, snapshot);
    assert_eq!(
        journal.owner.gaussian_lineage(&scope("run1"))?,
        Some(&observed)
    );
    Ok(())
}

#[test]
fn expired_return_changes_revision_without_replacing_lineage_or_cursor() -> TestResult {
    let fixture = Fixture::new();
    let mut journal = open(&fixture);
    seed(&mut journal);
    let initial = journal
        .owner
        .gaussian_lineage(&scope("run1"))?
        .ok_or("missing seed lineage")?
        .clone();
    let before = journal.snapshot(&scope("run1"))?;
    let dispatch = journal.admit_gaussian(
        input(
            "late-lineage",
            CellGaussianTransitionV1::Observe(GaussianPairwiseObservationV1::Negative),
        ),
        || 21,
    )?;
    let admission = dispatch.admission();
    let returned = first_return_fixture(admission, /*completed*/ 22);
    let receipt = journal.record_gaussian_return(
        &scope("run1"),
        &id("late-lineage"),
        admission.semantic_digest(),
        returned,
        /*now_micros*/ 100,
    )?;
    assert_eq!(receipt.disposition(), CellGaussianDispositionV1::Expired);
    let after = journal.snapshot(&scope("run1"))?;
    assert_eq!(after.checkpoint, before.checkpoint);
    assert_eq!(after.revision, before.revision + 1);
    assert_eq!(
        journal.owner.gaussian_lineage(&scope("run1"))?,
        Some(&initial)
    );
    drop(journal);
    let journal = open(&fixture);
    assert_eq!(journal.snapshot(&scope("run1"))?, after);
    assert_eq!(
        journal.owner.gaussian_lineage(&scope("run1"))?,
        Some(&initial)
    );
    Ok(())
}

#[test]
fn migration_shape_has_distinct_origin_and_legacy_decoder_stays_strict() -> TestResult {
    let fixture = Fixture::new();
    let mut journal = open(&fixture);
    seed(&mut journal);
    let snapshot = journal.snapshot(&scope("run1"))?;
    let source = snapshot.checkpoint.as_ref().ok_or("missing source")?;
    let source_bytes = source.numeric_frame().as_bytes().to_vec();
    let mut model = MODEL.to_vec();
    model[32] ^= 0x80;
    let target = CellGaussianKernelV1::capture(
        &model,
        Generation::new(/*value*/ 8)?,
        d("normalizer"),
        d("runtime"),
        CellGaussianWorkerBindingV1 {
            worker_digest: d("fixture-worker"),
            archive_digest: d("fixture-static-archive"),
        },
    )?;
    let request = GaussianPriorMigrationRequestV1::capture_numeric(
        MODEL,
        &model,
        source.numeric_frame(),
        source.monotonic_micros(),
        8,
    )?;
    // Shape only: no claim that these bytes came from a migration worker.
    let mut raw = vec![0; GAUSSIAN_PRIOR_MIGRATION_OUTPUT_BYTES_V1];
    raw[..8].copy_from_slice(b"GPEOUT01");
    for (offset, value) in [
        (8, 1_u64),
        (16, 10),
        (24, 7),
        (32, 8),
        (40, 0),
        (48, 1),
        (56, 1),
    ] {
        raw[offset..offset + 8].copy_from_slice(&value.to_le_bytes());
    }
    raw[64..].copy_from_slice(SEED);
    raw[96..128].copy_from_slice(&model[32..64]);
    raw[136..144].copy_from_slice(&8_u64.to_le_bytes());
    let reply = request.decode_output(&raw)?;
    let material = GaussianMigrationCheckpointInputV1 {
        target: &target,
        target_body: d("new-body"),
        proposal: d("complete-proposal"),
        source,
        request: &request,
        reply: &reply,
    };
    let checkpoint = CellGaussianCheckpointV1::capture_migrated_numeric(&material)?;
    assert_eq!(checkpoint.sequence(), source.sequence());
    assert_eq!(checkpoint.monotonic_micros(), source.monotonic_micros());
    assert_eq!(checkpoint.previous_checkpoint_digest(), source.digest());
    assert_eq!(checkpoint.numeric_frame().cursor(), 0);
    assert_eq!(checkpoint.numeric_frame().generation(), 8);
    assert_eq!(
        checkpoint.complete_model_digest(),
        target.complete_model_digest()
    );
    assert_eq!(
        CellGaussianCheckpointV1::decode_retained(&target, checkpoint.retained_bytes()),
        Err(CellExecutionError::JournalCorrupt),
    );
    assert_eq!(
        CellGaussianCheckpointV1::decode_migrated_retained(&material, checkpoint.retained_bytes())?,
        checkpoint,
    );
    let mut corrupt = checkpoint.retained_bytes().to_vec();
    corrupt[208] ^= 1;
    assert_eq!(
        CellGaussianCheckpointV1::decode_migrated_retained(&material, &corrupt),
        Err(CellExecutionError::JournalCorrupt),
    );
    // Shape-only helpers never install public numeric DTOs in the journal.
    assert_eq!(journal.snapshot(&scope("run1"))?, snapshot);
    assert_eq!(source.numeric_frame().as_bytes(), source_bytes);
    Ok(())
}
