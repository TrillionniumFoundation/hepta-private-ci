#[test]
fn corrupt_complete_record_with_torn_tail_never_modifies_the_reference_journal() {
    let directory = TempDir::new().unwrap_or_else(|error| panic!("tempdir: {error}"));
    let plan = plan(b"candidate-artifact");
    let path = directory.path().join("split.ledger");
    let ledger = CellSplitLedgerV1::create(&path, plan.clone())
        .unwrap_or_else(|error| panic!("create: {error:?}"));
    drop(ledger);
    let mut damaged = fs::read(&path).unwrap_or_else(|error| panic!("read: {error}"));
    damaged.extend_from_slice(b"invalid-complete-record\nunterminated-tail");
    fs::write(&path, &damaged).unwrap_or_else(|error| panic!("damage: {error}"));
    assert!(matches!(
        CellSplitLedgerV1::recover(&path, plan),
        Err(CellSplitExecutionErrorV1::CorruptJournal)
    ));
    assert_eq!(
        fs::read(&path).unwrap_or_else(|error| panic!("read after rejected recovery: {error}")),
        damaged
    );
}

struct CountedJournalInput<R> {
    inner: R,
    bytes_read: u64,
}

impl<R: Read> Read for CountedJournalInput<R> {
    fn read(&mut self, buffer: &mut [u8]) -> io::Result<usize> {
        let bytes = self.inner.read(buffer)?;
        self.bytes_read += bytes as u64;
        Ok(bytes)
    }
}

#[test]
fn oversized_reference_journal_reads_only_the_limit_and_one_sentinel_byte() {
    let mut input = CountedJournalInput {
        inner: io::repeat(0x55).take(MAX_JOURNAL_BYTES + 4096),
        bytes_read: 0,
    };
    assert!(matches!(
        read_journal_bytes(&mut input),
        Err(CellSplitExecutionErrorV1::JournalTooLarge)
    ));
    assert_eq!(input.bytes_read, MAX_JOURNAL_BYTES + 1);
}
