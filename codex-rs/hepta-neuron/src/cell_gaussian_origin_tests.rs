//! Structural provenance views only; no worker or adoption authorization.

use super::migration_plan::target_and_reply;
use super::*;
use crate::cell_journal::JournalFile;
use crate::cell_journal::gaussian_genesis::unissued_bootstrap;
use crate::cell_journal::gaussian_origin::GaussianOriginObservationV2;
use crate::cell_journal::gaussian_origin::GaussianPredecessorObservationV2;
use crate::cell_journal::replay_journal;
use pretty_assertions::assert_eq;
use std::io::Seek;
use std::io::SeekFrom;

type TestResult = Result<(), Box<dyn std::error::Error>>;

#[test]
fn origin_v2_preserves_v1_observation_predecessor_and_complete_source() -> TestResult {
    let fixture = Fixture::new();
    let mut source = open(&fixture);
    let seed_receipt = seed(&mut source);
    let first = source
        .snapshot(&scope("run1"))?
        .checkpoint
        .ok_or("missing seed")?;
    let seed_view = source.observe_gaussian_origin_v2(&scope("run1"), first.digest())?;
    assert_eq!(
        seed_view.predecessor,
        GaussianPredecessorObservationV2::Seed
    );
    assert_eq!(
        seed_view.current.origin,
        GaussianOriginObservationV2::Returned(seed_receipt)
    );
    let dispatch = source.admit_gaussian(
        input(
            "first-origin",
            CellGaussianTransitionV1::Observe(GaussianPairwiseObservationV1::Negative),
        ),
        || 21,
    )?;
    let admission = dispatch.admission();
    let receipt = source.record_gaussian_return(
        &scope("run1"),
        &id("first-origin"),
        admission.semantic_digest(),
        first_return_fixture(admission, /*completed*/ 22),
        /*now_micros*/ 23,
    )?;
    let original = journal_bytes(&mut source);
    let current = source
        .snapshot(&scope("run1"))?
        .checkpoint
        .ok_or("missing current")?;
    let old = source.witnessed_gaussian_source_pair(
        &scope("run1"),
        receipt.operation_id(),
        receipt.semantic_digest(),
    )?;
    let view = source.observe_gaussian_origin_v2(&scope("run1"), current.digest())?;
    assert_eq!(view.current.snapshot, old.current.partition_snapshot);
    assert_eq!(
        view.current.origin,
        GaussianOriginObservationV2::Returned(receipt)
    );
    let GaussianPredecessorObservationV2::Observation(previous) = view.predecessor else {
        return Err("observation predecessor was relabelled".into());
    };
    assert_eq!(
        previous.snapshot,
        old.predecessor
            .ok_or("missing original predecessor")?
            .partition_snapshot
    );
    assert_eq!(view.current.lineage.edits(), 0);
    assert_eq!(journal_bytes(&mut source), original);
    Ok(())
}

#[test]
fn migration_origin_has_same_cursor_parent_and_never_a_return_receipt() -> TestResult {
    let source_fixture = Fixture::new();
    let target_fixture = Fixture::new();
    let mut source = open(&source_fixture);
    let receipt = seed(&mut source);
    let snapshot = source.snapshot(&scope("run1"))?;
    let old = snapshot.checkpoint.as_ref().ok_or("missing source")?;
    let (target_spec, reply) = target_and_reply(old)?;
    let plan = source.prepare_unissued_gaussian_migration(
        &scope("run1"),
        receipt.operation_id(),
        receipt.semantic_digest(),
        id("origin-migration"),
        target_spec.clone(),
        &reply,
    )?;
    source.fence_gaussian_source(plan.source_fence_request().clone())?;
    let payload = source.retain_unissued_gaussian_migration(&plan)?;
    let mut target = CellOwnerJournalV1::open_with_bootstrap(
        JournalFile::Unlocked(target_fixture.file("journal")),
        target_fixture.witness(),
        vec![target_spec.clone()],
        /*max_records*/ 64,
        Some(unissued_bootstrap(&payload)?),
    )?;
    let before = journal_bytes(&mut target);
    let view = target.observe_gaussian_origin_v2(&scope("run1"), payload.checkpoint().digest())?;
    let GaussianOriginObservationV2::UnissuedMigration {
        identity,
        proposal,
        source_fence,
    } = view.current.origin
    else {
        return Err("migration was relabelled as RETURN".into());
    };
    assert_eq!(identity, payload.identity());
    assert_eq!(proposal, plan.source_fence_request().proposal_digest);
    assert_eq!(&source_fence, payload.receipt().source_fence());
    let GaussianPredecessorObservationV2::MigrationSource {
        checkpoint,
        lineage,
    } = view.predecessor
    else {
        return Err("migration parent was relabelled as t-1".into());
    };
    assert_eq!(&*checkpoint, old);
    assert_eq!(lineage, *payload.source_lineage());
    assert_eq!(view.current.lineage.edits(), 1);
    assert_eq!(
        view.current.snapshot.checkpoint.as_ref(),
        Some(payload.checkpoint())
    );
    assert!(
        target
            .witnessed_gaussian_source_pair(
                &scope("run1"),
                &id("origin-migration"),
                plan.source_fence_request().proposal_digest,
            )
            .is_err()
    );
    assert_eq!(
        target.require_writable(&scope("run1")),
        Err(CellExecutionError::OwnerUnavailable)
    );
    assert_eq!(journal_bytes(&mut target), before);
    drop(target);
    let mut target = CellOwnerJournalV1::open_with_bootstrap(
        JournalFile::Unlocked(target_fixture.file("journal")),
        target_fixture.witness(),
        vec![target_spec],
        /*max_records*/ 64,
        Some(unissued_bootstrap(&payload)?),
    )?;
    assert!(matches!(
        target
            .observe_gaussian_origin_v2(&scope("run1"), payload.checkpoint().digest())?
            .predecessor,
        GaussianPredecessorObservationV2::MigrationSource { .. },
    ));
    assert_eq!(journal_bytes(&mut target), before);
    Ok(())
}

#[test]
fn full_private_replay_comparison_includes_fence_when_checkpoint_does_not_change() -> TestResult {
    let fixture = Fixture::new();
    let mut source = open(&fixture);
    let receipt = seed(&mut source);
    let before = source.snapshot(&scope("run1"))?;
    let old = before.checkpoint.as_ref().ok_or("missing seed")?;
    let replayed = replay_journal(
        &mut source.file,
        &source.header,
        &source.specs,
        source.max_records,
        source.head,
        source.genesis.as_ref(),
    )?;
    let (target, reply) = target_and_reply(old)?;
    let plan = source.prepare_unissued_gaussian_migration(
        &scope("run1"),
        receipt.operation_id(),
        receipt.semantic_digest(),
        id("fence-origin"),
        target,
        &reply,
    )?;
    source.fence_gaussian_source(plan.source_fence_request().clone())?;
    assert_eq!(source.snapshot(&scope("run1"))?, before);
    assert_eq!(
        source
            .owner
            .check_gaussian_origin_replay(&replayed.owner, &scope("run1")),
        Err(CellExecutionError::CommitUncertain),
    );
    let current = source.observe_gaussian_origin_v2(&scope("run1"), old.digest())?;
    assert_eq!(current.current_snapshot, before);
    assert!(
        source
            .gaussian_source_fence_receipt(&scope("run1"))?
            .is_some()
    );
    Ok(())
}

#[test]
fn origin_scan_checks_complete_suffix_and_restores_cursor_on_corruption() -> TestResult {
    let fixture = Fixture::new();
    let mut source = open(&fixture);
    seed(&mut source);
    let current = source
        .snapshot(&scope("run1"))?
        .checkpoint
        .ok_or("missing seed")?;
    let original = journal_bytes(&mut source);
    let mut corrupt = original;
    let tail = corrupt.last_mut().ok_or("missing anchor")?;
    *tail ^= 1;
    std::fs::write(fixture.0.join("journal"), &corrupt)?;
    source.file.seek(SeekFrom::Start(3))?;
    assert_eq!(
        source.observe_gaussian_origin_v2(&scope("run1"), current.digest()),
        Err(CellExecutionError::JournalCorrupt),
    );
    assert_eq!(source.file.stream_position()?, 3);
    assert_eq!(
        source.require_writable(&scope("run1")),
        Err(CellExecutionError::CommitUncertain)
    );
    assert_eq!(std::fs::read(fixture.0.join("journal"))?, corrupt);
    Ok(())
}
