//! Original File/witness structural tests only. The reply helper is synthetic
//! shape material; these tests do not execute or authorize prior arithmetic.

use super::*;
use pretty_assertions::assert_eq;

type TestResult = Result<(), Box<dyn std::error::Error>>;
type Target = CellJournalPartitionV1<CellGaussianKernelV1>;

pub(super) fn target_and_reply(
    checkpoint: &CellGaussianCheckpointV1,
) -> Result<(Target, GaussianPriorMigrationReplyV1), Box<dyn std::error::Error>> {
    let mut model = MODEL.to_vec();
    model[32] ^= 0x80;
    let mut target = partitions(MODEL).remove(0);
    target.writer_epoch = 2;
    target.definition.bundle_digest = d("migration-target-bundle");
    let kernel = CellGaussianKernelV1::capture(
        &model,
        Generation::new(/*value*/ 8)?,
        d("normalizer"),
        d("runtime"),
        CellGaussianWorkerBindingV1 {
            worker_digest: d("fixture-worker"),
            archive_digest: d("fixture-static-archive"),
        },
    )?;
    target.definition.runtime.generation = kernel.generation();
    target.definition.runtime.calibration.generation = kernel.generation();
    target.definition.runtime.head_digest = kernel.complete_model_digest();
    target.definition.runtime.weights_digest = kernel.complete_model_digest();
    target.definition.runtime.native_config_digest = kernel.digest();
    target.definition.native = kernel;
    let request = GaussianPriorMigrationRequestV1::capture_numeric(
        MODEL,
        &model,
        checkpoint.numeric_frame(),
        checkpoint.monotonic_micros(),
        8,
    )?;
    let mut raw = vec![0; GAUSSIAN_PRIOR_MIGRATION_OUTPUT_BYTES_V1];
    raw[..8].copy_from_slice(b"GPEOUT01");
    for (offset, value) in [
        (8, 1),
        (16, checkpoint.monotonic_micros()),
        (24, 7),
        (32, 8),
        (40, checkpoint.numeric_frame().cursor()),
        (48, 1),
        (56, 1),
    ] {
        raw[offset..offset + 8].copy_from_slice(&value.to_le_bytes());
    }
    raw[64..].copy_from_slice(checkpoint.numeric_frame().as_bytes());
    raw[96..128].copy_from_slice(&model[32..64]);
    raw[136..144].copy_from_slice(&8_u64.to_le_bytes());
    Ok((target, request.decode_output(&raw)?))
}

#[test]
fn unissued_plan_needs_original_durable_fence_and_exact_full_retry() -> TestResult {
    let fixture = Fixture::new();
    let mut source = open(&fixture);
    let receipt = seed(&mut source);
    let snapshot = source.snapshot(&scope("run1"))?;
    let (target, reply) = target_and_reply(snapshot.checkpoint.as_ref().ok_or("missing seed")?)?;
    let original = journal_bytes(&mut source);
    let plan = source.prepare_unissued_gaussian_migration(
        &scope("run1"),
        &id("seed"),
        receipt.semantic_digest(),
        id("prior-edit"),
        target.clone(),
        &reply,
    )?;
    assert_eq!(journal_bytes(&mut source), original);
    assert_eq!(
        source.retain_unissued_gaussian_migration(&plan),
        Err(CellExecutionError::PartitionFenced),
    );
    let fence = source.fence_gaussian_source(plan.source_fence_request().clone())?;
    let fenced = journal_bytes(&mut source);
    let payload = source.retain_unissued_gaussian_migration(&plan)?;
    assert_eq!(
        source.fence_gaussian_source(plan.source_fence_request().clone())?,
        fence,
    );
    assert_eq!(source.retain_unissued_gaussian_migration(&plan)?, payload);
    assert_eq!(
        source.decode_unissued_gaussian_migration(target, payload.as_bytes())?,
        payload,
    );
    assert_eq!(source.snapshot(&scope("run1"))?, snapshot);
    assert_eq!(journal_bytes(&mut source), fenced);
    assert_eq!(
        source.reset_at_frontier(
            &scope("run1"),
            d("changed-frontier"),
            /*writer_epoch*/ 2
        ),
        Err(CellExecutionError::PartitionFenced),
    );
    Ok(())
}

#[test]
fn cold_source_replay_rebuilds_payload_and_rejects_every_changed_extent() -> TestResult {
    let fixture = Fixture::new();
    let mut source = open(&fixture);
    let receipt = seed(&mut source);
    let snapshot = source.snapshot(&scope("run1"))?;
    let (target, reply) = target_and_reply(snapshot.checkpoint.as_ref().ok_or("missing seed")?)?;
    let plan = source.prepare_unissued_gaussian_migration(
        &scope("run1"),
        &id("seed"),
        receipt.semantic_digest(),
        id("cold-prior-edit"),
        target.clone(),
        &reply,
    )?;
    source.fence_gaussian_source(plan.source_fence_request().clone())?;
    let payload = source.retain_unissued_gaussian_migration(&plan)?;
    let original = journal_bytes(&mut source);
    drop(source);
    let mut source = open(&fixture);
    assert_eq!(
        source.decode_unissued_gaussian_migration(target.clone(), payload.as_bytes())?,
        payload,
    );
    for offset in [0, 8, 16, payload.as_bytes().len() - 1] {
        let mut corrupt = payload.as_bytes().to_vec();
        corrupt[offset] ^= 1;
        assert!(
            source
                .decode_unissued_gaussian_migration(target.clone(), &corrupt)
                .is_err()
        );
    }
    let mut extended = payload.as_bytes().to_vec();
    extended.push(0);
    assert!(
        source
            .decode_unissued_gaussian_migration(target, &extended)
            .is_err()
    );
    assert_eq!(journal_bytes(&mut source), original);
    Ok(())
}

#[test]
fn unchanged_checkpoint_does_not_hide_a_changed_owner_revision() -> TestResult {
    let fixture = Fixture::new();
    let mut source = open(&fixture);
    let receipt = seed(&mut source);
    let before = source.snapshot(&scope("run1"))?;
    let (target, reply) = target_and_reply(before.checkpoint.as_ref().ok_or("missing seed")?)?;
    let plan = source.prepare_unissued_gaussian_migration(
        &scope("run1"),
        &id("seed"),
        receipt.semantic_digest(),
        id("stale-prior-edit"),
        target,
        &reply,
    )?;
    let dispatch = source.admit_gaussian(
        input(
            "late",
            CellGaussianTransitionV1::Observe(GaussianPairwiseObservationV1::Negative),
        ),
        || 21,
    )?;
    let admission = dispatch.admission();
    source.record_gaussian_return(
        &scope("run1"),
        &id("late"),
        admission.semantic_digest(),
        first_return_fixture(admission, /*completed*/ 22),
        /*now_micros*/ 100,
    )?;
    let current = source.snapshot(&scope("run1"))?;
    assert_eq!(current.checkpoint, before.checkpoint);
    assert_ne!(current.revision, before.revision);
    let original = journal_bytes(&mut source);
    assert_eq!(
        source.fence_gaussian_source(plan.source_fence_request().clone()),
        Err(CellExecutionError::CommitConflict),
    );
    assert_eq!(journal_bytes(&mut source), original);
    Ok(())
}

#[test]
fn unissued_target_cannot_change_frontier_epoch_candidates_or_runtime() -> TestResult {
    let fixture = Fixture::new();
    let mut source = open(&fixture);
    let receipt = seed(&mut source);
    let snapshot = source.snapshot(&scope("run1"))?;
    let (target, reply) = target_and_reply(snapshot.checkpoint.as_ref().ok_or("missing seed")?)?;
    let mut changed_frontier = target.clone();
    changed_frontier.source_frontier = d("other-source");
    let mut changed_epoch = target.clone();
    changed_epoch.writer_epoch += 1;
    let mut changed_candidates = target.clone();
    changed_candidates.definition.candidates.reverse();
    let mut changed_queue = target;
    changed_queue.definition.max_queue_age_micros += 1;
    let original = journal_bytes(&mut source);
    for target in [
        changed_frontier,
        changed_epoch,
        changed_candidates,
        changed_queue,
    ] {
        assert!(
            source
                .prepare_unissued_gaussian_migration(
                    &scope("run1"),
                    &id("seed"),
                    receipt.semantic_digest(),
                    id("incompatible-target"),
                    target,
                    &reply,
                )
                .is_err()
        );
    }
    assert_eq!(journal_bytes(&mut source), original);
    Ok(())
}

#[test]
fn pending_original_work_refuses_plan_without_consuming_it() -> TestResult {
    let fixture = Fixture::new();
    let mut source = open(&fixture);
    let receipt = seed(&mut source);
    let snapshot = source.snapshot(&scope("run1"))?;
    let (target, reply) = target_and_reply(snapshot.checkpoint.as_ref().ok_or("missing seed")?)?;
    let dispatch = source.admit_gaussian(
        input(
            "pending",
            CellGaussianTransitionV1::Observe(GaussianPairwiseObservationV1::Negative),
        ),
        || 21,
    )?;
    drop(dispatch);
    let pending = source.pending_gaussian(&scope("run1"))?;
    let original = journal_bytes(&mut source);
    assert_eq!(
        source.prepare_unissued_gaussian_migration(
            &scope("run1"),
            &id("seed"),
            receipt.semantic_digest(),
            id("pending-edit"),
            target,
            &reply,
        ),
        Err(CellExecutionError::InferencePending),
    );
    assert_eq!(source.pending_gaussian(&scope("run1"))?, pending);
    assert_eq!(journal_bytes(&mut source), original);
    Ok(())
}
