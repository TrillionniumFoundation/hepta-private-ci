//! Faults stay in the original File/witness domain, with no numeric execution.

use super::*;
use pretty_assertions::assert_eq;

#[test]
fn lineage_fence_lost_witness_ack_requires_original_recovery_and_no_reappend() -> TestResult {
    let fixture = Fixture::new();
    let fail = Arc::new(AtomicBool::new(false));
    let witness = FailOnce {
        inner: fixture.witness(),
        fail: Arc::clone(&fail),
    };
    let mut journal =
        CellOwnerJournalV1::open(fixture.file("journal"), witness, partitions(MODEL), 64)?;
    seed(&mut journal);
    let request = request(&mut journal, d("uncertain-lineage-proposal"))?;
    let snapshot = journal.snapshot(&scope("run1"))?;
    fail.store(true, Ordering::SeqCst);
    assert_eq!(
        journal.fence_gaussian_lineage_v2(request.clone()),
        Err(CellExecutionError::CommitUncertain)
    );
    assert!(!journal.healthy);
    let complete = journal_bytes(&mut journal);
    assert_eq!(
        journal.fence_gaussian_lineage_v2(request.clone()),
        Err(CellExecutionError::CommitUncertain)
    );
    assert_eq!(journal_bytes(&mut journal), complete);
    journal.recover()?;
    let receipt = journal.fence_gaussian_lineage_v2(request.clone())?;
    assert_eq!(
        journal.witness.current()?,
        Some(receipt.fence_frame_anchor())
    );
    assert_eq!(journal.snapshot(&scope("run1"))?, snapshot);
    assert_eq!(journal_bytes(&mut journal), complete);
    drop(journal);
    let mut reopened = open(&fixture);
    assert_eq!(reopened.fence_gaussian_lineage_v2(request)?, receipt);
    assert_eq!(reopened.snapshot(&scope("run1"))?, snapshot);
    assert_eq!(journal_bytes(&mut reopened), complete);
    Ok(())
}

#[test]
fn lineage_bytes_cannot_replace_replayed_e_root_or_origin_even_with_valid_chain() -> TestResult {
    let fixture = Fixture::new();
    let mut journal = open(&fixture);
    seed(&mut journal);
    let request = request(&mut journal, d("lineage-codec-proposal"))?;
    let prefix = journal_bytes(&mut journal);
    journal.fence_gaussian_lineage_v2(request.clone())?;
    let complete = journal_bytes(&mut journal);
    let size = u32::from_be_bytes(complete[prefix.len()..prefix.len() + 4].try_into()?) as usize;
    let payload = &complete[prefix.len() + 4..prefix.len() + 4 + size];
    let lineage = request.lineage().binding_bytes()?;
    let start = payload
        .len()
        .checked_sub(lineage.len())
        .ok_or("missing lineage")?;
    assert_eq!(&payload[start..], &lineage);
    assert_eq!(&payload[start..start + 8], b"HPTAGL01");
    // Root checkpoint, E, origin discriminant and origin predecessor.
    for relative in [8, 87, 88, lineage.len() - 1] {
        let mut changed = payload.to_vec();
        changed[start + relative] ^= 1;
        let anchor = crate::cell_journal::next_anchor(
            &journal.header,
            Some(request.expected_source().observed_anchor),
            &changed,
        )?;
        let mut raw = prefix.clone();
        raw.extend_from_slice(&(changed.len() as u32).to_be_bytes());
        raw.extend_from_slice(&changed);
        raw.extend_from_slice(anchor.checkpoint_digest.as_array());
        let copy = Fixture::new();
        std::fs::write(copy.0.join("journal"), &raw)?;
        let witness = copy.witness();
        let witness_before = std::fs::read(copy.0.join("witness"))?;
        assert!(matches!(
            CellOwnerJournalV1::open(copy.file("journal"), witness, partitions(MODEL), 64),
            Err(CellExecutionError::JournalCorrupt),
        ));
        assert_eq!(std::fs::read(copy.0.join("journal"))?, raw);
        assert_eq!(std::fs::read(copy.0.join("witness"))?, witness_before);
    }
    assert_eq!(journal_bytes(&mut journal), complete);
    Ok(())
}
