use super::*;

type TestResult<T = ()> = Result<T, Box<dyn std::error::Error>>;

fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

fn admission(proposal: &str) -> TestResult<IterationTerminalAdmissionV1> {
    Ok(IterationTerminalAdmissionV1 {
        envelope_id: StableId::new("iteration:preflight")?,
        envelope_digest: digest("envelope"),
        freeze_digest: digest("freeze"),
        proposal_id: StableId::new(proposal)?,
        candidate_generation: 2,
        kind: IterationPlasticityKindV1::Parameter,
        disposition: IterationPlasticityTerminalDispositionV1::ParameterCommitted,
        request_digest: digest("request"),
        coverage_digest: digest("coverage"),
    })
}

#[test]
fn read_only_admission_never_advances_file_sequence_or_identity() -> TestResult {
    let file = tempfile::NamedTempFile::new()?;
    let mut journal = DurableIterationTerminalJournalV1::bootstrap_new(
        file.reopen()?,
        digest("scope"),
        /*writer_fence*/ 7,
        /*maximum_records*/ 2,
    )?;
    let original_position = journal.file.stream_position()?;
    let before = journal.test_bytes_preserving_cursor()?;
    assert_eq!(journal.file.stream_position()?, original_position);
    journal.check_admission(&admission("proposal:one")?)?;
    journal.check_admission(&admission("proposal:one")?)?;
    assert_eq!(journal.record_count(), 0);
    assert!(journal.frame_digests.is_empty());
    assert_eq!(journal.test_bytes_preserving_cursor()?, before);
    assert_eq!(journal.file.stream_position()?, original_position);
    Ok(())
}

#[test]
fn frame_capacity_preflight_matches_existing_encoder_at_exact_boundary() -> TestResult {
    for proposal in ["p".to_owned(), "proposal:long".repeat(8)] {
        let value = admission(&proposal)?;
        let expected = value.encoded_frame_length()?;
        let mut receipt = admission(&proposal)?
            .into_receipt(digest("actual payload"), /*observed_unix_seconds*/ 50);
        receipt.sequence = 1;
        let encoded = encode_frame(&mut receipt)?;
        assert_eq!(expected, u64::try_from(encoded.len())?);
        let file = tempfile::NamedTempFile::new()?;
        let mut journal = DurableIterationTerminalJournalV1::bootstrap_new(
            file.reopen()?,
            digest("scope"),
            /*writer_fence*/ 7,
            /*maximum_records*/ 2,
        )?;
        let before = journal.test_bytes_preserving_cursor()?;
        let boundary = u64::try_from(before.len())? + expected;
        journal.check_admission_with_file_capacity(&value, boundary)?;
        assert!(matches!(
            journal.check_admission_with_file_capacity(&value, boundary - 1),
            Err(DurableIterationJournalErrorV1::Capacity)
        ));
        assert_eq!(journal.record_count(), 0);
        assert_eq!(journal.test_bytes_preserving_cursor()?, before);
    }
    Ok(())
}

#[test]
fn full_journal_accepts_known_identity_without_returning_or_changing_terminal() -> TestResult {
    let file = tempfile::NamedTempFile::new()?;
    let mut journal = DurableIterationTerminalJournalV1::bootstrap_new(
        file.reopen()?,
        digest("scope"),
        /*writer_fence*/ 7,
        /*maximum_records*/ 1,
    )?;
    let terminal = journal.append(
        admission("proposal:one")?
            .into_receipt(digest("actual payload"), /*observed_unix_seconds*/ 50),
    )?;
    let before = journal.test_bytes_preserving_cursor()?;
    let _: () = journal.check_admission_with_file_capacity(
        &admission("proposal:one")?,
        /*maximum_file_bytes*/ 0,
    )?;
    assert!(matches!(
        journal.check_admission(&admission("proposal:two")?),
        Err(DurableIterationJournalErrorV1::Capacity)
    ));
    let mut changed = admission("proposal:one")?;
    changed.coverage_digest = digest("different known coverage");
    assert!(matches!(
        journal.check_admission(&changed),
        Err(DurableIterationJournalErrorV1::Conflict)
    ));
    assert_eq!(journal.lookup(&terminal)?, Some(&terminal));
    assert_eq!(journal.record_count(), 1);
    assert_eq!(journal.test_bytes_preserving_cursor()?, before);
    Ok(())
}

#[test]
fn poisoned_or_invalid_admission_fails_without_modifying_original_journal() -> TestResult {
    let file = tempfile::NamedTempFile::new()?;
    let mut journal = DurableIterationTerminalJournalV1::bootstrap_new(
        file.reopen()?,
        digest("scope"),
        /*writer_fence*/ 7,
        /*maximum_records*/ 2,
    )?;
    let before = journal.test_bytes_preserving_cursor()?;
    let mut invalid = admission("proposal:one")?;
    invalid.request_digest = Digest32::ZERO;
    assert!(matches!(
        journal.check_admission(&invalid),
        Err(DurableIterationJournalErrorV1::Corrupt)
    ));
    journal.poisoned = true;
    assert!(matches!(
        journal.check_admission(&admission("proposal:one")?),
        Err(DurableIterationJournalErrorV1::Poisoned)
    ));
    assert_eq!(journal.record_count(), 0);
    assert_eq!(journal.test_bytes_preserving_cursor()?, before);
    Ok(())
}
