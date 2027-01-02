//! Original File/witness tests; imported numerical bytes, no worker or issuer.

use super::migration_plan::target_and_reply;
use super::*;
use crate::cell_journal::GaussianLineageFenceRequestV2;
use crate::cell_journal::JournalFile;
use crate::cell_journal::gaussian_genesis::unissued_bootstrap;
use pretty_assertions::assert_eq;

type TestResult = Result<(), Box<dyn std::error::Error>>;

fn request<W: AnchorWitnessStore>(
    journal: &mut CellOwnerJournalV1<W, CellGaussianKernelV1>,
    proposal: Digest32,
) -> Result<GaussianLineageFenceRequestV2, CellExecutionError> {
    let checkpoint = journal
        .snapshot(&scope("run1"))?
        .checkpoint
        .ok_or(CellExecutionError::CommitConflict)?;
    journal.prepare_gaussian_lineage_fence_v2(
        &scope("run1"),
        checkpoint.digest(),
        id("lineage-migration"),
        proposal,
    )
}

#[test]
fn lineage_fence_exact_cold_retry_keeps_source_and_record_domains() -> TestResult {
    let fixture = Fixture::new();
    let mut journal = open(&fixture);
    let original_receipt = seed(&mut journal);
    let snapshot = journal.snapshot(&scope("run1"))?;
    let request = request(&mut journal, d("lineage-proposal"))?;
    let conflict = journal.prepare_gaussian_lineage_fence_v2(
        &scope("run1"),
        request.expected_source().checkpoint_digest,
        id("lineage-migration"),
        d("other-proposal"),
    )?;
    let receipt = journal.fence_gaussian_lineage_v2(request.clone())?;
    assert_eq!(receipt.request(), &request);
    assert_eq!(
        receipt.fence_frame_anchor().sequence,
        request.expected_source().observed_anchor.sequence + 1
    );
    assert_eq!(
        receipt.authority(),
        codex_hepta_types::AuthorityPosture::DENY_ALL
    );
    assert_eq!(request.lineage().edits(), 0);
    let original = journal_bytes(&mut journal);
    for _ in 0..2 {
        assert_eq!(journal.snapshot(&scope("run1"))?, snapshot);
        assert_eq!(journal.fence_gaussian_lineage_v2(request.clone())?, receipt);
        assert_eq!(
            journal.gaussian_lineage_fence_receipt_v2(&scope("run1"))?,
            Some(receipt.clone())
        );
        assert_eq!(journal.gaussian_source_fence_receipt(&scope("run1"))?, None);
        assert_eq!(journal.parent_fence_receipt(&scope("run1"))?, None);
        assert_eq!(
            journal.fence_gaussian_lineage_v2(conflict.clone()),
            Err(CellExecutionError::OperationConflict)
        );
        assert_eq!(
            journal.require_writable(&scope("run1")),
            Err(CellExecutionError::PartitionFenced)
        );
        assert_eq!(
            journal.reset_at_frontier(&scope("run1"), d("rollback-source"), 2),
            Err(CellExecutionError::PartitionFenced)
        );
        assert_eq!(
            journal.gaussian_receipt(
                &scope("run1"),
                original_receipt.operation_id(),
                original_receipt.semantic_digest(),
            )?,
            Some(original_receipt.clone())
        );
        assert_eq!(
            journal.owner.gaussian_lineage(&scope("run1"))?,
            Some(request.lineage())
        );
        assert_eq!(journal_bytes(&mut journal), original);
        drop(journal);
        journal = open(&fixture);
    }
    let advanced = JournalAnchor {
        sequence: receipt.fence_frame_anchor().sequence + 1,
        checkpoint_digest: d("independent-current-witness"),
    };
    journal
        .witness
        .compare_and_swap(Some(receipt.fence_frame_anchor()), advanced)?;
    assert_eq!(
        journal.fence_gaussian_lineage_v2(request),
        Err(CellExecutionError::CommitUncertain)
    );
    assert_eq!(journal_bytes(&mut journal), original);
    Ok(())
}

#[test]
fn pending_and_rejected_observation_revision_cannot_reuse_old_claim() -> TestResult {
    let fixture = Fixture::new();
    let mut journal = open(&fixture);
    seed(&mut journal);
    let stale = request(&mut journal, d("lineage-proposal"))?;
    let before = journal.snapshot(&scope("run1"))?;
    let dispatch = journal.admit_gaussian(
        input(
            "late-lineage",
            CellGaussianTransitionV1::Observe(GaussianPairwiseObservationV1::Negative),
        ),
        || 21,
    )?;
    let pending_bytes = journal_bytes(&mut journal);
    assert_eq!(
        request(&mut journal, d("pending-proposal")),
        Err(CellExecutionError::InferencePending)
    );
    assert_eq!(journal_bytes(&mut journal), pending_bytes);
    let admission = dispatch.admission();
    let late = journal.record_gaussian_return(
        &scope("run1"),
        &id("late-lineage"),
        admission.semantic_digest(),
        first_return_fixture(admission, 22),
        /*now_micros*/ 100,
    )?;
    assert_ne!(late.disposition(), CellGaussianDispositionV1::Committed);
    let after = journal.snapshot(&scope("run1"))?;
    assert_eq!(after.checkpoint, before.checkpoint);
    assert_eq!(after.revision, before.revision + 1);
    let before_fence = journal_bytes(&mut journal);
    assert_eq!(
        journal.fence_gaussian_lineage_v2(stale),
        Err(CellExecutionError::CommitConflict)
    );
    assert_eq!(journal_bytes(&mut journal), before_fence);
    let current = request(&mut journal, d("current-proposal"))?;
    assert_eq!(current.expected_source().revision, after.revision);
    assert_eq!(current.lineage().edits(), 0);
    journal.fence_gaussian_lineage_v2(current)?;
    assert_eq!(journal.snapshot(&scope("run1"))?, after);
    Ok(())
}

#[test]
fn unissued_migration_genesis_cannot_use_new_source_fence_as_issuer() -> TestResult {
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
        id("unissued-lineage"),
        target_spec.clone(),
        &reply,
    )?;
    source.fence_gaussian_source(plan.source_fence_request().clone())?;
    let payload = source.retain_unissued_gaussian_migration(&plan)?;
    let mut target = CellOwnerJournalV1::open_with_bootstrap(
        JournalFile::Unlocked(target_fixture.file("journal")),
        target_fixture.witness(),
        vec![target_spec],
        64,
        Some(unissued_bootstrap(&payload)?),
    )?;
    let original = journal_bytes(&mut target);
    let original_snapshot = target.snapshot(&scope("run1"))?;
    assert_eq!(
        target
            .owner
            .gaussian_lineage(&scope("run1"))?
            .ok_or("missing lineage")?
            .edits(),
        1
    );
    assert_eq!(
        request(&mut target, d("attempted-second-edit")),
        Err(CellExecutionError::OwnerUnavailable)
    );
    assert_eq!(
        target.gaussian_lineage_fence_receipt_v2(&scope("run1"))?,
        None
    );
    assert_eq!(target.snapshot(&scope("run1"))?, original_snapshot);
    assert_eq!(journal_bytes(&mut target), original);
    Ok(())
}

#[test]
fn lineage_fence_keeps_original_shared_capacity_and_other_scope_progress() -> TestResult {
    for max_records in [4, 64] {
        let fixture = Fixture::new();
        let mut specs = partitions(MODEL);
        let mut other_spec = specs[0].clone();
        other_spec.scope = scope("run2");
        specs.push(other_spec);
        let mut journal = CellOwnerJournalV1::open(
            fixture.file("journal"),
            fixture.witness(),
            specs,
            max_records,
        )?;
        seed(&mut journal);
        let mut other = input("other-seed", CellGaussianTransitionV1::Seed);
        other.scope = scope("run2");
        let dispatch = journal.admit_gaussian(other, || 11)?;
        let request = request(&mut journal, d("shared-proposal"))?;
        let before = journal_bytes(&mut journal);
        let fenced = if max_records == 4 {
            assert_eq!(
                journal.fence_gaussian_lineage_v2(request),
                Err(CellExecutionError::CapacityExceeded)
            );
            assert_eq!(journal_bytes(&mut journal), before);
            None
        } else {
            Some(journal.fence_gaussian_lineage_v2(request)?)
        };
        let admission = dispatch.admission();
        journal.record_gaussian_return(
            &scope("run2"),
            &id("other-seed"),
            admission.semantic_digest(),
            returned(admission, SEED, 12),
            13,
        )?;
        journal.require_writable(&scope("run2"))?;
        if let Some(receipt) = fenced {
            let after = journal_bytes(&mut journal);
            assert_eq!(
                journal.fence_gaussian_lineage_v2(receipt.request().clone())?,
                receipt
            );
            assert_eq!(journal_bytes(&mut journal), after);
        }
    }
    Ok(())
}

#[path = "cell_gaussian_lineage_fence_fault_tests.rs"]
mod faults;
