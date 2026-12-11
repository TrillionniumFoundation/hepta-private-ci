use super::*;
use std::fs::OpenOptions;

type TestResult<T = ()> = Result<T, Box<dyn std::error::Error>>;

fn digest(value: &[u8]) -> Digest32 {
    Digest32::of_bytes(value)
}

fn terminal(proposal: &str, request: &[u8]) -> TestResult<IterationPlasticityTerminalReceiptV1> {
    Ok(IterationPlasticityTerminalReceiptV1 {
        sequence: 0,
        envelope_id: StableId::new("envelope:journal:v2")?,
        envelope_digest: digest(b"envelope"),
        freeze_digest: digest(b"freeze"),
        proposal_id: StableId::new(proposal)?,
        candidate_generation: 2,
        kind: IterationPlasticityKindV1::Parameter,
        disposition: IterationPlasticityTerminalDispositionV1::ParameterCommitted,
        request_digest: digest(request),
        terminal_payload_digest: digest(b"terminal"),
        coverage_digest: digest(b"coverage"),
        observed_unix_seconds: 10,
        predecessor_frame_digest: Digest32::ZERO,
        frame_digest: Digest32::ZERO,
    })
}

fn open(path: &std::path::Path) -> std::io::Result<File> {
    OpenOptions::new().read(true).write(true).open(path)
}

#[test]
fn protected_journal_reopens_replays_and_preserves_chain() -> TestResult {
    let fixture = tempfile::NamedTempFile::new()?;
    let scope = digest(b"scope");
    let (first, second) = {
        let mut journal =
            DurableIterationTerminalJournalV1::bootstrap_new(open(fixture.path())?, scope, 7, 8)?;
        let first = journal.append(terminal("proposal:one", b"request:one")?)?;
        let second = journal.append(terminal("proposal:two", b"request:two")?)?;
        assert_eq!(second.predecessor_frame_digest, first.frame_digest);
        assert_eq!(
            journal.append(terminal("proposal:one", b"request:one")?)?,
            first
        );
        (first, second)
    };
    let journal = DurableIterationTerminalJournalV1::reopen(open(fixture.path())?, scope, 7, 8)?;
    assert_eq!(journal.record_count(), 2);
    assert_eq!(
        journal.lookup(&terminal("proposal:one", b"request:one")?)?,
        Some(&first)
    );
    assert_eq!(
        journal.lookup(&terminal("proposal:two", b"request:two")?)?,
        Some(&second)
    );
    Ok(())
}

#[test]
fn complete_frame_with_corrupt_prefix_length_is_not_truncated() -> TestResult {
    let fixture = tempfile::NamedTempFile::new()?;
    let scope = digest(b"scope");
    {
        let mut journal =
            DurableIterationTerminalJournalV1::bootstrap_new(open(fixture.path())?, scope, 9, 8)?;
        journal.append(terminal("proposal:length", b"request")?)?;
    }
    let mut bytes = std::fs::read(fixture.path())?;
    let length_offset = HEADER_BYTES + 8;
    let length = u32::from_be_bytes(bytes[length_offset..length_offset + 4].try_into()?);
    let changed = length + 1;
    bytes[length_offset..length_offset + 4].copy_from_slice(&changed.to_be_bytes());
    bytes[length_offset + 4..length_offset + 8].copy_from_slice(&(!changed).to_be_bytes());
    std::fs::write(fixture.path(), &bytes)?;
    assert!(matches!(
        DurableIterationTerminalJournalV1::reopen(open(fixture.path())?, scope, 9, 8),
        Err(DurableIterationJournalErrorV1::Corrupt)
    ));
    assert_eq!(std::fs::read(fixture.path())?, bytes);
    Ok(())
}

#[test]
fn partial_final_frame_is_the_only_repairable_tail() -> TestResult {
    let fixture = tempfile::NamedTempFile::new()?;
    let scope = digest(b"scope");
    {
        let mut journal =
            DurableIterationTerminalJournalV1::bootstrap_new(open(fixture.path())?, scope, 11, 8)?;
        journal.append(terminal("proposal:tail", b"request")?)?;
    }
    let valid_length = std::fs::metadata(fixture.path())?.len();
    {
        let mut file = OpenOptions::new().append(true).open(fixture.path())?;
        file.write_all(FRAME_MAGIC)?;
        file.write_all(&100_u32.to_be_bytes())?;
        file.write_all(&(!100_u32).to_be_bytes())?;
        file.write_all(b"partial")?;
        file.sync_all()?;
    }
    let journal = DurableIterationTerminalJournalV1::reopen(open(fixture.path())?, scope, 11, 8)?;
    assert_eq!(journal.record_count(), 1);
    assert_eq!(std::fs::metadata(fixture.path())?.len(), valid_length);
    Ok(())
}

#[test]
fn complete_frame_mutation_corpus_fails_closed() -> TestResult {
    let source = tempfile::NamedTempFile::new()?;
    let scope = digest(b"scope");
    {
        let mut journal =
            DurableIterationTerminalJournalV1::bootstrap_new(open(source.path())?, scope, 13, 8)?;
        journal.append(terminal("proposal:mutation", b"request")?)?;
    }
    let bytes = std::fs::read(source.path())?;
    for index in HEADER_BYTES..bytes.len() {
        let fixture = tempfile::NamedTempFile::new()?;
        let mut changed = bytes.clone();
        changed[index] ^= 0x01;
        std::fs::write(fixture.path(), &changed)?;
        assert!(
            DurableIterationTerminalJournalV1::reopen(open(fixture.path())?, scope, 13, 8).is_err(),
            "mutation at byte {index} was accepted"
        );
        assert_eq!(
            std::fs::read(fixture.path())?,
            changed,
            "mutation at byte {index} was modified during rejected recovery"
        );
    }
    Ok(())
}

#[test]
fn capacity_and_second_writer_fail_closed() -> TestResult {
    let fixture = tempfile::NamedTempFile::new()?;
    let scope = digest(b"scope");
    let mut journal =
        DurableIterationTerminalJournalV1::bootstrap_new(open(fixture.path())?, scope, 15, 2)?;
    assert!(matches!(
        DurableIterationTerminalJournalV1::reopen(open(fixture.path())?, scope, 15, 2),
        Err(DurableIterationJournalErrorV1::Busy)
    ));
    journal.append(terminal("proposal:one", b"one")?)?;
    journal.append(terminal("proposal:two", b"two")?)?;
    assert_eq!(
        journal.append(terminal("proposal:three", b"three")?),
        Err(DurableIterationJournalErrorV1::Capacity)
    );
    Ok(())
}

#[test]
fn every_valid_partial_prefix_recovers_without_losing_prior_receipts() -> TestResult {
    let source = tempfile::NamedTempFile::new()?;
    let scope = digest(b"short-tail");
    let first = {
        let mut journal =
            DurableIterationTerminalJournalV1::bootstrap_new(open(source.path())?, scope, 17, 8)?;
        journal.append(terminal("proposal:first", b"first")?)?
    };
    let original = std::fs::read(source.path())?;
    let mut next = terminal("proposal:next", b"next")?;
    next.sequence = 2;
    next.predecessor_frame_digest = first.frame_digest;
    let frame = encode_frame(&mut next)?;
    for retained in 1..FRAME_PREFIX_BYTES {
        let fixture = tempfile::NamedTempFile::new()?;
        let mut interrupted = original.clone();
        interrupted.extend_from_slice(&frame[..retained]);
        std::fs::write(fixture.path(), interrupted)?;
        let journal =
            DurableIterationTerminalJournalV1::reopen(open(fixture.path())?, scope, 17, 8)?;
        assert_eq!(
            journal.lookup(&terminal("proposal:first", b"first")?)?,
            Some(&first)
        );
        drop(journal);
        assert_eq!(std::fs::read(fixture.path())?, original);
    }
    Ok(())
}

#[test]
fn invalid_partial_prefix_is_preserved_for_recovery() -> TestResult {
    let source = tempfile::NamedTempFile::new()?;
    let scope = digest(b"short-invalid");
    {
        let mut journal =
            DurableIterationTerminalJournalV1::bootstrap_new(open(source.path())?, scope, 19, 8)?;
        journal.append(terminal("proposal:first", b"first")?)?;
    }
    let original = std::fs::read(source.path())?;
    let mut bad_length = FRAME_MAGIC.to_vec();
    bad_length.extend_from_slice(&0_u32.to_be_bytes());
    let mut bad_complement = FRAME_MAGIC.to_vec();
    bad_complement.extend_from_slice(&100_u32.to_be_bytes());
    bad_complement.push(0);
    for tail in [b"not-frame".to_vec(), bad_length, bad_complement] {
        let fixture = tempfile::NamedTempFile::new()?;
        let mut bytes = original.clone();
        bytes.extend_from_slice(&tail);
        std::fs::write(fixture.path(), &bytes)?;
        assert!(matches!(
            DurableIterationTerminalJournalV1::reopen(open(fixture.path())?, scope, 19, 8),
            Err(DurableIterationJournalErrorV1::Corrupt)
        ));
        assert_eq!(std::fs::read(fixture.path())?, bytes);
    }
    Ok(())
}

#[test]
fn indeterminate_append_prevents_reads_from_stale_in_memory_history() -> TestResult {
    let fixture = tempfile::NamedTempFile::new()?;
    let scope = digest(b"indeterminate");
    let mut journal =
        DurableIterationTerminalJournalV1::bootstrap_new(open(fixture.path())?, scope, 23, 8)?;
    let first = journal.append(terminal("proposal:first", b"first")?)?;
    // A read-only descriptor is a controlled local write-error fixture. The
    // original lock remains held until the replacement descriptor is open.
    let read_only = File::open(fixture.path())?;
    journal.file = LockedFile(read_only);
    assert!(matches!(
        journal.append(terminal("proposal:next", b"next")?),
        Err(DurableIterationJournalErrorV1::Indeterminate(_))
    ));
    assert_eq!(journal.record_count(), 1);
    assert_eq!(journal.frame_digests, vec![first.frame_digest]);
    assert!(matches!(
        journal.lookup(&terminal("proposal:first", b"first")?),
        Err(DurableIterationJournalErrorV1::Poisoned)
    ));
    assert!(matches!(
        journal.append(terminal("proposal:first", b"first")?),
        Err(DurableIterationJournalErrorV1::Poisoned)
    ));
    drop(journal);
    let reopened = DurableIterationTerminalJournalV1::reopen(open(fixture.path())?, scope, 23, 8)?;
    assert_eq!(
        reopened.lookup(&terminal("proposal:first", b"first")?)?,
        Some(&first)
    );
    Ok(())
}
