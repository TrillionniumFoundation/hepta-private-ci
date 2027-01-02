//! Structural original-File bootstraps. No prior worker/selection/clock
//! issuer is simulated: every restored partition stays explicitly unissued.

use super::migration_plan::target_and_reply;
use super::*;
use crate::cell_journal::JournalFile;
use crate::cell_journal::gaussian_genesis::read_unissued_payload;
use crate::cell_journal::gaussian_genesis::unissued_bootstrap;
use crate::cell_journal::gaussian_migration::UnissuedGaussianMigrationPayloadV1;
use crate::cell_journal::initial_owner;
use pretty_assertions::assert_eq;

type TestResult = Result<(), Box<dyn std::error::Error>>;
type Journal = CellOwnerJournalV1<FileAnchorWitnessStore, CellGaussianKernelV1>;

fn material(
    source: &mut Journal,
    operation: &StableId,
    semantic: Digest32,
) -> Result<UnissuedGaussianMigrationPayloadV1, Box<dyn std::error::Error>> {
    let snapshot = source.snapshot(&scope("run1"))?;
    let (target, reply) = target_and_reply(snapshot.checkpoint.as_ref().ok_or("missing source")?)?;
    let plan = source.prepare_unissued_gaussian_migration(
        &scope("run1"),
        operation,
        semantic,
        id("unissued-genesis"),
        target,
        &reply,
    )?;
    source.fence_gaussian_source(plan.source_fence_request().clone())?;
    Ok(source.retain_unissued_gaussian_migration(&plan)?)
}

/// Test-only call of the existing original bootstrap. No production writable
/// opener is added, and original require_writable rejects the installed state.
fn persist_fixture(
    fixture: &Fixture,
    payload: &UnissuedGaussianMigrationPayloadV1,
) -> Result<Journal, CellExecutionError> {
    CellOwnerJournalV1::open_with_bootstrap(
        JournalFile::Unlocked(fixture.file("journal")),
        fixture.witness(),
        vec![payload.target().clone()],
        /*max_records*/ 64,
        Some(unissued_bootstrap(payload)?),
    )
}

#[test]
fn unissued_seed_and_t1_genesis_recover_complete_checkpoint_and_lineage() -> TestResult {
    for transition in [
        CellGaussianTransitionV1::Seed,
        CellGaussianTransitionV1::Observe(GaussianPairwiseObservationV1::Negative),
    ] {
        let source_fixture = Fixture::new();
        let target_fixture = Fixture::new();
        let mut source = open(&source_fixture);
        let mut receipt = seed(&mut source);
        if let CellGaussianTransitionV1::Observe(_) = transition {
            let dispatch = source.admit_gaussian(input("observed", transition), || 21)?;
            let admission = dispatch.admission();
            receipt = source.record_gaussian_return(
                &scope("run1"),
                &id("observed"),
                admission.semantic_digest(),
                first_return_fixture(admission, /*completed*/ 22),
                /*now_micros*/ 23,
            )?;
        }
        let previous = source.snapshot(&scope("run1"))?;
        let payload = material(
            &mut source,
            receipt.operation_id(),
            receipt.semantic_digest(),
        )?;
        let mut target = persist_fixture(&target_fixture, &payload)?;
        let expected = target.snapshot(&scope("run1"))?;
        let checkpoint = expected.checkpoint.as_ref().ok_or("missing target")?;
        let old = previous
            .checkpoint
            .as_ref()
            .ok_or("missing old checkpoint")?;
        assert_eq!(checkpoint, payload.checkpoint());
        assert_eq!(checkpoint.sequence(), old.sequence());
        assert_eq!(checkpoint.monotonic_micros(), old.monotonic_micros());
        assert_eq!(expected.revision, 1);
        assert_eq!(payload.receipt().lineage().edits(), 1);
        assert_eq!(
            payload.receipt().lineage().root_checkpoint(),
            payload.source_lineage().root_checkpoint(),
        );
        let original = journal_bytes(&mut target);
        let anchor = target.witness.current()?;
        drop(target);
        drop(source);
        let mut source = open(&source_fixture);
        let readback = CellOwnerJournalReadbackV1::read_unissued_gaussian_genesis(
            target_fixture.file("journal"),
            target_fixture.witness(),
            &mut source,
            payload.target().clone(),
            payload.identity(),
            /*max_records*/ 64,
        )?;
        assert_eq!(readback.snapshot(&scope("run1"))?, expected);
        assert_eq!(
            readback.unissued_gaussian_genesis_receipt()?,
            payload.receipt().clone()
        );
        drop(readback);
        assert_eq!(std::fs::read(target_fixture.0.join("journal"))?, original);
        assert_eq!(target_fixture.witness().current()?, anchor);
    }
    Ok(())
}

#[test]
fn unissued_genesis_never_becomes_writable_even_through_original_bootstrap() -> TestResult {
    let source_fixture = Fixture::new();
    let target_fixture = Fixture::new();
    let mut source = open(&source_fixture);
    let receipt = seed(&mut source);
    let payload = material(
        &mut source,
        receipt.operation_id(),
        receipt.semantic_digest(),
    )?;
    let mut target = persist_fixture(&target_fixture, &payload)?;
    let before = (
        target.snapshot(&scope("run1"))?,
        target.owner.gaussian_lineage(&scope("run1"))?.cloned(),
        journal_bytes(&mut target),
        target.witness.current()?,
    );
    assert_eq!(
        target.require_writable(&scope("run1")),
        Err(CellExecutionError::OwnerUnavailable)
    );
    assert_eq!(
        target.reset_at_frontier(&scope("run1"), d("new-frontier"), /*writer_epoch*/ 3),
        Err(CellExecutionError::OwnerUnavailable),
    );
    assert!(matches!(
        target.admit_gaussian(
            input(
                "post-migration",
                CellGaussianTransitionV1::Observe(GaussianPairwiseObservationV1::Negative)
            ),
            || 21,
        ),
        Err(CellExecutionError::OwnerUnavailable),
    ));
    assert_eq!(
        (
            target.snapshot(&scope("run1"))?,
            target.owner.gaussian_lineage(&scope("run1"))?.cloned(),
            journal_bytes(&mut target),
            target.witness.current()?,
        ),
        before,
    );
    drop(target);
    let mut target = persist_fixture(&target_fixture, &payload)?;
    assert_eq!(
        target.require_writable(&scope("run1")),
        Err(CellExecutionError::OwnerUnavailable)
    );
    assert_eq!(journal_bytes(&mut target), before.2);
    Ok(())
}

#[test]
fn legacy_and_multitarget_readers_do_not_downgrade_single_gaussian_genesis() -> TestResult {
    let source_fixture = Fixture::new();
    let target_fixture = Fixture::new();
    let mut source = open(&source_fixture);
    let receipt = seed(&mut source);
    let payload = material(
        &mut source,
        receipt.operation_id(),
        receipt.semantic_digest(),
    )?;
    let target = persist_fixture(&target_fixture, &payload)?;
    drop(target);
    assert!(
        CellOwnerJournalV1::open(
            target_fixture.file("journal"),
            target_fixture.witness(),
            vec![payload.target().clone()],
            /*max_records*/ 64,
        )
        .is_err()
    );
    let original = std::fs::read(target_fixture.0.join("journal"))?;
    assert_eq!(
        crate::cell_journal::genesis::read_retained_payload(
            &mut target_fixture.file("journal"),
            &target_fixture.witness(),
            std::slice::from_ref(payload.target()),
            payload.identity(),
            /*max_records*/ 64,
        ),
        Err(CellExecutionError::CapacityExceeded),
    );
    assert_eq!(
        read_unissued_payload(
            &mut target_fixture.file("journal"),
            &target_fixture.witness(),
            &[payload.target().clone(), payload.target().clone()],
            payload.identity(),
            /*max_records*/ 64,
        ),
        Err(CellExecutionError::CapacityExceeded),
    );
    assert_eq!(std::fs::read(target_fixture.0.join("journal"))?, original);
    Ok(())
}

#[test]
fn target_readback_needs_the_actual_fenced_source_and_exact_identity() -> TestResult {
    let source_fixture = Fixture::new();
    let target_fixture = Fixture::new();
    let other_fixture = Fixture::new();
    let mut source = open(&source_fixture);
    let receipt = seed(&mut source);
    let payload = material(
        &mut source,
        receipt.operation_id(),
        receipt.semantic_digest(),
    )?;
    drop(persist_fixture(&target_fixture, &payload)?);
    let mut other = open(&other_fixture);
    seed(&mut other);
    let original = std::fs::read(target_fixture.0.join("journal"))?;
    assert!(
        CellOwnerJournalReadbackV1::read_unissued_gaussian_genesis(
            target_fixture.file("journal"),
            target_fixture.witness(),
            &mut other,
            payload.target().clone(),
            payload.identity(),
            /*max_records*/ 64,
        )
        .is_err()
    );
    assert!(
        CellOwnerJournalReadbackV1::read_unissued_gaussian_genesis(
            target_fixture.file("journal"),
            target_fixture.witness(),
            &mut source,
            payload.target().clone(),
            d("other-genesis"),
            /*max_records*/ 64,
        )
        .is_err()
    );
    assert_eq!(std::fs::read(target_fixture.0.join("journal"))?, original);
    Ok(())
}

#[test]
fn missing_acknowledged_bytes_and_unwitnessed_tail_are_not_repaired_by_readback() -> TestResult {
    let source_fixture = Fixture::new();
    let target_fixture = Fixture::new();
    let mut source = open(&source_fixture);
    let receipt = seed(&mut source);
    let payload = material(
        &mut source,
        receipt.operation_id(),
        receipt.semantic_digest(),
    )?;
    let target = persist_fixture(&target_fixture, &payload)?;
    let anchor = target.witness.current()?;
    drop(target);
    let path = target_fixture.0.join("journal");
    let original = std::fs::read(&path)?;
    let cut = &original[..original.len() - 1];
    std::fs::write(&path, cut)?;
    assert!(matches!(
        CellOwnerJournalReadbackV1::read_unissued_gaussian_genesis(
            target_fixture.file("journal"),
            target_fixture.witness(),
            &mut source,
            payload.target().clone(),
            payload.identity(),
            /*max_records*/ 64,
        ),
        Err(CellExecutionError::AcknowledgedHistoryMissing),
    ));
    assert_eq!(std::fs::read(&path)?, cut);
    let mut extra = original;
    extra.push(0);
    std::fs::write(&path, &extra)?;
    assert!(
        CellOwnerJournalReadbackV1::read_unissued_gaussian_genesis(
            target_fixture.file("journal"),
            target_fixture.witness(),
            &mut source,
            payload.target().clone(),
            payload.identity(),
            /*max_records*/ 64,
        )
        .is_err()
    );
    assert_eq!(std::fs::read(&path)?, extra);
    assert_eq!(target_fixture.witness().current()?, anchor);
    Ok(())
}

#[test]
fn returned_lineage_cannot_partially_install_a_migration_genesis() -> TestResult {
    let source_fixture = Fixture::new();
    let mut source = open(&source_fixture);
    seed(&mut source);
    let snapshot = source.snapshot(&scope("run1"))?;
    let checkpoint = snapshot.checkpoint.as_ref().ok_or("missing seed")?;
    let lineage = source
        .owner
        .gaussian_lineage(&scope("run1"))?
        .ok_or("missing lineage")?;
    let (target, _) = target_and_reply(checkpoint)?;
    let mut owner = initial_owner(&[target])?;
    let before = owner.snapshot(&scope("run1"))?;
    assert_eq!(
        owner.install_unissued_gaussian_genesis(std::slice::from_ref(checkpoint), lineage),
        Err(CellExecutionError::JournalCorrupt),
    );
    assert_eq!(owner.snapshot(&scope("run1"))?, before);
    assert_eq!(owner.gaussian_lineage(&scope("run1"))?, None);
    assert_eq!(owner.require_writable(&scope("run1")), Ok(()));
    Ok(())
}
