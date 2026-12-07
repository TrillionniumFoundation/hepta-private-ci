use super::codec::terminal_receipt_digest;
use super::*;

type TestResult<T = ()> = Result<T, Box<dyn StdError>>;

fn digest(value: &[u8]) -> Digest32 {
    Digest32::of_bytes(value)
}
fn parameter_receipt() -> TestResult<SelfIterationParameterReceiptV1> {
    let mut receipt = SelfIterationParameterReceiptV1 {
        envelope_digest: digest(b"envelope"),
        coverage_receipt_digest: digest(b"coverage"),
        proposal_id: StableId::new("proposal:terminal:1")?,
        proposal_digest: digest(b"proposal"),
        registry_sequence: 1,
        registry_frame_digest: digest(b"registry-frame"),
        committed_anchor_frame_digest: digest(b"anchor"),
        product_composition_digest: digest(b"composition"),
        terminal: SelfIterationPlasticityTerminalV1::ParameterCandidatesAppended,
        receipt_digest: Digest32::ZERO,
    };
    let record = TerminalRecordV1::from(receipt.clone());
    receipt.receipt_digest = terminal_receipt_digest(&record);
    Ok(receipt)
}

#[test]
fn journal_is_durable_idempotent_and_generation_monotonic() -> TestResult {
    let temp = tempfile::tempdir().expect("tempdir");
    let home = temp.path().canonicalize().expect("home");
    let receipt = parameter_receipt()?;
    let anchor = {
        let mut journal = SelfIterationTerminalJournalV1::open_for_parts(
            &home,
            "agent-terminal",
            /*current_generation*/ 7,
            /*maximum_records*/ 8,
        )
        .expect("open");
        let first = journal.append_parameter(receipt.clone()).expect("append");
        assert_eq!(
            first.disposition,
            SelfIterationTerminalAppendDispositionV1::Inserted
        );
        let replay = journal.append_parameter(receipt).expect("replay");
        assert_eq!(
            replay.disposition,
            SelfIterationTerminalAppendDispositionV1::Unchanged
        );
        journal.current_anchor().expect("anchor")
    };
    let journal = SelfIterationTerminalJournalV1::open_for_parts(
        &home,
        "agent-terminal",
        /*current_generation*/ 8,
        /*maximum_records*/ 8,
    )
    .expect("reopen");
    assert_eq!(journal.current_anchor(), Some(anchor));
    assert_eq!(journal.record_count(), 1);
    drop(journal);
    assert!(matches!(
        SelfIterationTerminalJournalV1::open_for_parts(
            &home,
            "agent-terminal",
            /*current_generation*/ 6,
            /*maximum_records*/ 8,
        ),
        Err(SelfIterationTerminalJournalErrorV1::GenerationRollback)
    ));
    Ok(())
}

#[test]
fn drift_conflicts_and_incomplete_tail_is_repaired() -> TestResult {
    let temp = tempfile::tempdir().expect("tempdir");
    let home = temp.path().canonicalize().expect("home");
    let valid_length = {
        let mut journal = SelfIterationTerminalJournalV1::open_for_parts(
            &home,
            "agent-terminal",
            /*current_generation*/ 3,
            /*maximum_records*/ 8,
        )
        .expect("open");
        let receipt = parameter_receipt()?;
        journal.append_parameter(receipt.clone()).expect("append");
        let mut drift = receipt;
        drift.product_composition_digest = digest(b"drift");
        let mut record = TerminalRecordV1::from(drift.clone());
        drift.receipt_digest = terminal_receipt_digest(&record);
        record = TerminalRecordV1::from(drift.clone());
        assert_eq!(drift.receipt_digest, terminal_receipt_digest(&record));
        assert!(matches!(
            journal.append_parameter(drift),
            Err(SelfIterationTerminalJournalErrorV1::Conflict)
        ));
        journal.file.metadata().expect("metadata").len()
    };
    let path = home.join(FILE_NAME);
    let mut file = std::fs::OpenOptions::new()
        .append(true)
        .open(&path)
        .expect("tail file");
    file.write_all(&[0, 0, 0]).expect("tail");
    file.sync_all().expect("tail sync");
    drop(file);
    let journal = SelfIterationTerminalJournalV1::open_for_parts(
        &home,
        "agent-terminal",
        /*current_generation*/ 3,
        /*maximum_records*/ 8,
    )
    .expect("repair");
    assert_eq!(
        journal.file.metadata().expect("metadata").len(),
        valid_length
    );
    Ok(())
}

#[test]
fn complete_corrupt_frame_fails_closed_without_rewrite() -> TestResult {
    let temp = tempfile::tempdir().expect("tempdir");
    let home = temp.path().canonicalize().expect("home");
    {
        let mut journal = SelfIterationTerminalJournalV1::open_for_parts(
            &home,
            "agent-terminal",
            /*current_generation*/ 4,
            /*maximum_records*/ 8,
        )
        .expect("open");
        journal
            .append_parameter(parameter_receipt()?)
            .expect("append");
    }
    let path = home.join(FILE_NAME);
    let mut bytes = std::fs::read(&path).expect("read");
    let last = bytes.len() - 1;
    bytes[last] ^= 0x80;
    std::fs::write(&path, &bytes).expect("corrupt");
    assert!(matches!(
        SelfIterationTerminalJournalV1::open_for_parts(
            &home,
            "agent-terminal",
            /*current_generation*/ 4,
            /*maximum_records*/ 8,
        ),
        Err(SelfIterationTerminalJournalErrorV1::Corrupt)
    ));
    assert_eq!(std::fs::read(&path).expect("read again"), bytes);
    Ok(())
}

#[test]
fn hard_linked_incomplete_tail_is_rejected_before_repair() -> Result<(), Box<dyn StdError>> {
    let temp = tempfile::tempdir()?;
    let home = temp.path().canonicalize()?;
    {
        let mut journal = SelfIterationTerminalJournalV1::open_for_parts(
            &home,
            "agent-terminal",
            /*current_generation*/ 4,
            /*maximum_records*/ 8,
        )?;
        journal.append_parameter(parameter_receipt()?)?;
    }
    let path = home.join(FILE_NAME);
    let mut file = std::fs::OpenOptions::new()
        .append(/*append*/ true)
        .open(&path)?;
    file.write_all(&[0, 0, 0])?;
    file.sync_all()?;
    drop(file);
    let before = std::fs::read(&path)?;
    let alias = home.join("external-journal-alias");
    std::fs::hard_link(&path, &alias)?;
    assert!(
        SelfIterationTerminalJournalV1::open_for_parts(
            &home,
            "agent-terminal",
            /*current_generation*/ 4,
            /*maximum_records*/ 8,
        )
        .is_err()
    );
    assert_eq!(std::fs::read(&path)?, before);
    assert_eq!(std::fs::read(&alias)?, before);
    Ok(())
}
